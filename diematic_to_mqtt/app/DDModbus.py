#!/usr/bin/env python
# -*- coding: utf-8 -*-
import threading
import logging
import socket
import time
import traceback

def calc_crc(data):
    crc = 0xFFFF
    for pos in data:
        crc ^= pos 
        for i in range(8):
            if ((crc & 1) != 0):
                crc >>= 1
                crc ^= 0xA001
            else:
                crc >>= 1
    return crc

#class used to define a structure of several continuous registers
class RegisterSet:
	address=0;
	data=list();
	
	def __init__(self,address,data):
		self.address=address;
		self.data=data;
		
	def __str__(self):
		return('Reg:'+str(self.address)+' data: '+str(self.data));
		
  
class slaveRequest:
	FRAME_MIN_LENGTH=0x08;
	FRAME_MAX_LENGTH=0x102;
	
	def __init__(self,data):
		#logger
		self.logger = logging.getLogger(__name__)
		self.valid=False;
		self.modbusAddress=0;
		self.modbusFunctionCode=0;
		self.R_W=False;
		self.regAddress=0;
		self.regNb=0;
		self.byteCount = 0;
		self.data=dict();
		
		#check rough length
		if ((len(data) > self.FRAME_MAX_LENGTH) or (len(data) < self.FRAME_MIN_LENGTH )):
			self.logger.warning('Received Frame Length Error: '+ str(len(data)) + 'max is: ' + str(self.FRAME_MAX_LENGTH));
			return;
		#get modbus function code
		self.modbusFunctionCode=data[1];

		#if modBus feature is READ_ANALOG_HOLDING_REGISTERS
		if (self.modbusFunctionCode == DDModbus.READ_ANALOG_HOLDING_REGISTERS):
			#check CRC
			crc=calc_crc(data[0:6]);
			if (crc!=0x100*data[7]+data[6]):
				self.logger.warning('READ_ANALOG_HOLDING_REGISTERS frame CRC error ');
				return;
			
			#save request informations
			self.valid=True;
			self.modbusAddress=data[0];
			self.R_W=True;
			self.regAddress=0x100*data[2]+data[3];
			self.regNb=0x100*data[4]+data[5];

			
		#if modBus feature is WRITE_MULTIPLE_REGISTERS
		if (self.modbusFunctionCode == DDModbus.WRITE_MULTIPLE_REGISTERS):
			#get register number
			regNumber=data[4]*0x100 + data[5];

			#check that byte nb is twice register number
			self.byteCount = data[6];
			if (2*regNumber != self.byteCount):
				self.logger.warning('WRITE_MULTIPLE_REGISTERS reg nb inconsistency');
				return;
				
			#calculate waited frame length
			frameLength=2*regNumber+9;

			#check frame size is not too short according waited frameLength
			if (frameLength > len(data)):
				self.logger.warning('WRITE_MULTIPLE_REGISTERS frame too short');
				return;
			
			#check CRC
			crc=calc_crc(data[0:frameLength-2]);
			if (crc!=0x100*data[frameLength-1]+data[frameLength-2]):
				self.logger.warning('WRITE_MULTIPLE_REGISTERS frame CRC error '+hex(crc));
				return;
				
			#save request informations
			self.valid=True;
			self.modbusAddress=data[0];
			self.R_W=False;
			self.regAddress=0x100*data[2]+data[3];
			self.regNb=0x100*data[4]+data[5]; 
			for i in range(0,self.regNb):
				self.data[self.regAddress+i]=0x100*data[7+2*i]+data[8+2*i];
			
	
class GatewayClosed(Exception):
	pass;

class DDModbus:
	ip=None; #serial port id
	port=None;
	CLEANING_TIMEOUT=0.1;
	SLAVE_RX_TIMEOUT=0.5;
	MASTER_RX_TIMEOUT=2.5;
	ANSWER_DELAY=0.02;
	OVERRIDE_MAX_AGE=10; #never change a value inside an older copy of the boiler registers
	READ_ANALOG_HOLDING_REGISTERS=0x03;
	WRITE_MULTIPLE_REGISTERS=0x10;
	
	ANSWER_FRAME_MIN_LENGTH=0x07;
	ANSWER_FRAME_MAX_LENGTH=0x200;

	lastValidSlaveFrameReceived = None; # used to store last frame of data received as slave following a WRITE message
	RESPOND_TO_READ_REQUESTS = True; # set to false for debug mode (no risk to send wrong values to the boiler)

	def __init__(self,ip,port):
		#logger
		self.logger = logging.getLogger(__name__)
		
		#socket definition and connection
		self.ip=ip;
		self.port=port;
		self.socket=socket.socket(socket.AF_INET, socket.SOCK_STREAM);
		self.socket.connect((self.ip,self.port));

		#data used by slaveFrames
		self.rxBuffer=bytearray();
		self.rxBytes=0;
		self.rxAddresses=dict();
		self.blocks=dict();
		self.blockTimes=dict();
		#values to give to the boiler instead of its own ones, when it reads its registers again
		self.overrides=dict();
		self.overridesSent=0;
		
	#an empty reception means that the gateway has closed the connection: stop, the add-on launcher will restart
	def receive(self):
		data=self.socket.recv(2048);
		if not data:
			raise GatewayClosed('Connection closed by the gateway');
		return(data);

	def clean(self):
		run= True;
		while run:
			try:
				self.socket.settimeout(DDModbus.CLEANING_TIMEOUT);
				data=self.socket.recv(2048);
				self.logger.debug('Cleaning of: '+str(len(data))+' bytes(s)');
			except socket.error as exc:
				run=False;

	#return the valid frames received for this slave address, after having answered to the last one
	#the gateway may split a frame in several parts, or join several frames
	def slaveFrames(self,modbusSlaveAddress):
		self.socket.settimeout(DDModbus.SLAVE_RX_TIMEOUT);
		try:
			data=self.receive();
		except socket.timeout:
			#silence on the bus: an incomplete frame will never be completed
			self.rxBuffer.clear();
			return([]);
		self.logger.debug('Received: '+data.hex());
		self.rxBytes+=len(data);
		self.rxBuffer.extend(data);

		frames=[];
		pos=end=0;
		while (pos+8<=len(self.rxBuffer)):
			function=self.rxBuffer[pos+1];
			if (function==DDModbus.READ_ANALOG_HOLDING_REGISTERS):
				length=8;
			elif (function==DDModbus.WRITE_MULTIPLE_REGISTERS):
				length=9+self.rxBuffer[pos+6];
			else:
				length=0;
			raw=bytes(self.rxBuffer[pos:pos+length]);
			if (length>0) and (len(raw)==length) and (calc_crc(raw[:-2])==raw[-2]+0x100*raw[-1]):
				frame=slaveRequest(raw);
				if frame.valid:
					self.rxAddresses[frame.modbusAddress]=self.rxAddresses.get(frame.modbusAddress,0)+1;
					frames.append((frame,raw));
				pos+=length;
				end=pos;
			else:
				pos+=1;
		del self.rxBuffer[:end];
		del self.rxBuffer[:-DDModbus.ANSWER_FRAME_MAX_LENGTH];

		#answer only if nothing else than filling bytes (zeros) follows: otherwise the boiler doesn't wait any more
		if frames and (not any(self.rxBuffer)) and (frames[-1][0].modbusAddress==modbusSlaveAddress):
			self.rxBuffer.clear();
			#let the boiler finish its filling bytes and release the bus
			time.sleep(DDModbus.ANSWER_DELAY);
			self.slaveAnswer(*frames[-1]);
		return([frame for frame,raw in frames if frame.modbusAddress==modbusSlaveAddress]);

	def slaveAnswer(self,frame,raw):
		block=(frame.regAddress,frame.regNb);
		if (frame.modbusFunctionCode==DDModbus.WRITE_MULTIPLE_REGISTERS):
			self.blocks[block]=raw[6:-2];
			self.blockTimes[block]=time.time();
			tx=bytearray(raw[0:6]);
		elif (block in self.blocks) and self.RESPOND_TO_READ_REQUESTS:
			#give back to the boiler the values that it has written, without any change except a requested setting
			values=bytearray(self.blocks[block]);
			if self.overrides and (time.time()-self.blockTimes[block]<self.OVERRIDE_MAX_AGE):
				for register,value in self.overrides.items():
					index=register-frame.regAddress;
					if (0<=index<frame.regNb):
						values[1+2*index:3+2*index]=value.to_bytes(2,'big');
						self.overridesSent+=1;
						self.logger.warning('Ecriture : registre '+str(register)+' = '+str(value)+' présenté à la chaudière');
			tx=bytearray(raw[0:2])+values;
		else:
			self.logger.debug('Read request without known values, no answer');
			return;
		crc=calc_crc(tx);
		tx.extend([crc & 0xFF,(crc >> 8) & 0xFF,0]);
		self.socket.send(tx);
		self.logger.debug('Response sent: '+tx.hex());

	#sentence written in the log when the boiler sends nothing usable
	def report(self):
		if (self.rxBytes==0):
			text='aucun octet reçu : vérifier la prise BUS DIEMATIC, les broches et la vitesse 9600 8N1';
		elif not self.rxAddresses:
			text=str(self.rxBytes)+' octets reçus mais illisibles : inverser A et B, vérifier 9600 8N1';
		else:
			text='bus lisible, trames par adresse : '+', '.join(hex(a)+' x'+str(n) for a,n in sorted(self.rxAddresses.items()))+'. Pas de données récentes pour cet add-on';
		self.rxBytes=0;
		self.rxAddresses=dict();
		return('Attente de la chaudière : '+text);

	def slaveRx(self,modbusSlaveAddress):
			try:
				self.socket.settimeout(DDModbus.SLAVE_RX_TIMEOUT);
				data=self.receive();
				self.logger.debug('Frame received: '+data.hex());
				
				#frame consistency check
				frame=slaveRequest(data);
				
				#if slave address is the expected one
				if ((modbusSlaveAddress!=0) and (frame.modbusAddress==modbusSlaveAddress)):
					#ack for WRITE_MULTIPLE_REGISTERS request
					if (frame.modbusFunctionCode==DDModbus.WRITE_MULTIPLE_REGISTERS):
						#record this frame to use it later when the boiler requests data
						self.lastValidSlaveFrameReceived = data[:];
						#send ACK
						self.logger.debug('Ack WRITE_MULTIPLE_REGISTERS frame');
						tx=bytearray();
						tx.extend(data[0:6]);
						crc=calc_crc(tx);
						tx.append(crc & 0xFF);
						tx.append((crc >> 8) & 0xFF);
						tx.append(0);
						self.socket.send(tx);
						self.logger.debug('Response sent:' + tx.hex());
					#ack for READ_ANALOG_HOLDING_REGISTERS
					elif (frame.modbusFunctionCode==DDModbus.READ_ANALOG_HOLDING_REGISTERS):
						# let's build a response - using the last received slave frame (without changing any value)
						self.logger.debug('We have this frame in memory to use as source for the data requested:' + self.lastValidSlaveFrameReceived.hex());
						origframe=slaveRequest(self.lastValidSlaveFrameReceived);
						# verify the frame we have in memory is containing what the request wants
						verif_modbus_address = (frame.modbusAddress == origframe.modbusAddress);
						verif_reg_address = (frame.regAddress == origframe.regAddress);
						verif_nbreg = (frame.regNb == origframe.regNb);
						self.logger.debug('prev frame address' + hex(origframe.modbusAddress) + ' matching? '+ str(verif_modbus_address));
						self.logger.debug('prev frame start address ' + hex(origframe.regAddress) + ' matching? '+ str(verif_reg_address));
						self.logger.debug('prev frame regnb ' + str(origframe.regNb) + ' matching? '+ str(verif_nbreg));
						if (verif_modbus_address and verif_nbreg and verif_reg_address):
							# build the message to send
							tx=bytearray();
							tx.extend(data[0:2]); #address + function
							tx.append(origframe.byteCount); #byte count
							tx.extend(self.lastValidSlaveFrameReceived[7:7+origframe.byteCount]); # data registers payload
							crc=calc_crc(tx);
							tx.append(crc & 0xFF);
							tx.append((crc >> 8) & 0xFF);
							tx.append(0);
							self.logger.debug('we need to send: ' + tx.hex());
							if self.RESPOND_TO_READ_REQUESTS:
								self.logger.debug('sending');
								self.socket.send(tx);
							else:
								self.logger.debug('not sending to boiler (virtual mode for debug)');
						else:
							self.logger.debug('not sending anything as frame in memory is not matching the request received')
				else:
					self.logger.debug('slave address is not matching expected list');

				return frame;
			except socket.error as exc:
				return False;
				
	def masterReadAnalog(self,modbusAddress,regAddress,regNb):
		
		#build request
		request=bytearray();
		request.append(modbusAddress);
		request.append(DDModbus.READ_ANALOG_HOLDING_REGISTERS);
		request.append((regAddress>>8)& 0xFF);
		request.append(regAddress & 0xFF);
		request.append((regNb>>8)& 0xFF);
		request.append(regNb & 0xFF);
		crc=calc_crc(request);
		request.append(crc & 0xFF);
		request.append((crc>>8)& 0xFF);
		request.append(0);
		
		#send it
		self.logger.debug('Send read request: '+request.hex());
		self.socket.send(request);
		
		#wait for answer
		try:
			self.socket.settimeout(DDModbus.MASTER_RX_TIMEOUT);
			answer=self.receive();
			self.logger.debug('Answer received: '+answer.hex());
			
			#check answer
			
			#check rough length
			if ((len(answer) > self.ANSWER_FRAME_MAX_LENGTH) or (len(answer) < self.ANSWER_FRAME_MIN_LENGTH )):
				self.logger.warning('Rough Answer Length Error');
				return;
		
			#check  modBus address
			if (answer[0] != modbusAddress):
				self.logger.warning('Answer modbus address Error');
				return;
			
			#check  modBus feature
			if (answer[1] != DDModbus.READ_ANALOG_HOLDING_REGISTERS):
				self.logger.warning('Answer modbus feature Error');
				return;
				
			#check byte nb
			if (answer[2] != 2*regNb):
				self.logger.warning('Answer byte number Error');
				return;
				
			#check length
			answerLength=5+answer[2];
			if ((len(answer) < answerLength )):
				self.logger.warning('Answer Length Error');
				return;
				
			#check CRC
			crc=calc_crc(answer[0:answerLength-2]);
			if (crc!=0x100*answer[answerLength-1]+answer[answerLength-2]):
				self.logger.warning('Answer CRC error ');
				return;
			self.logger.debug('Answer valid ');
			
			#return answer as dict
			data=dict();
			for i in range(0,regNb):
				data[regAddress+i]=0x100*answer[3+2*i]+answer[4+2*i];
			return(data);
			
		except socket.error as exc:
			self.logger.warning('No answer to masterReadAnalog');
			return;
			
	def masterWriteAnalog(self,modbusAddress,regAddress,data):
		#build request
		request=bytearray();
		#byte 0
		request.append(modbusAddress);
		#byte 1
		request.append(DDModbus.WRITE_MULTIPLE_REGISTERS);
		#byte 2 & 3
		request.append((regAddress>>8)& 0xFF);
		request.append(regAddress & 0xFF);
		#byte 4 & 5 Reg Nb
		request.append(0);
		request.append(len(data));
		#byte 6 byte Nb
		request.append(2*len(data));
		#data
		for reg in data:
			request.append((reg>>8)& 0xFF);
			request.append(reg & 0xFF);
			
		crc=calc_crc(request);
		request.append(crc & 0xFF);
		request.append((crc>>8)& 0xFF);
		request.append(0);
		
		#send it
		self.logger.info('Send write request: '+request.hex());
		self.socket.send(request);
		
		#wait for ack
		try:
			self.socket.settimeout(DDModbus.MASTER_RX_TIMEOUT);
			answer=self.receive();
			self.logger.debug('Ack received: '+answer.hex());
			#check ack
			waited_ack=request[0:6];
			crc=calc_crc(waited_ack);
			waited_ack.append(crc & 0xFF);
			waited_ack.append((crc>>8)& 0xFF);
			if (waited_ack==answer[0:8]):
				self.logger.info('Ack OK');
				return(True);
			else:
				self.logger.warning('Ack KO. Waited Ack was : '+waited_ack.hex());
				return(False);
			
			
		except socket.error as exc:
			self.logger.warning('No ack  to master write request');
			return(False);


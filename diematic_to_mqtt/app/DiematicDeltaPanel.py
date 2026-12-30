#!/usr/bin/env python
# -*- coding: utf-8 -*-

import logging
import time,datetime
from Diematic import Diematic,DDREGISTER

#Registers specific to Diematic Delta / m Delta (De Dietrich and Sofrel S500 register tables)
TEMP_CHAUD_CALC=74;
SMOKE_TEMP_DELTA=76;		#whole degrees
BASE_ECS_DELTA=89;		#same bits as 427
OPTIONS_B_C_DELTA=90;		#same bits as 428
SENSOR_FAULTS=116;
#counters of the second stage (tens, units)
NB_IMPULS_2=(79,253);
FCT_BRUL_2=(80,254);
#registers whose value is in the low byte only, the high byte may be a flag
BYTE_REGISTERS={DDREGISTER.HEURE,DDREGISTER.MINUTE,DDREGISTER.JOUR_SEMAINE,DDREGISTER.CONS_ANTIGEL_A,DDREGISTER.MODE_A,
	DDREGISTER.CONS_ANTIGEL_B,DDREGISTER.MODE_B,DDREGISTER.CONS_ANTIGEL_C,DDREGISTER.MODE_C,
	DDREGISTER.JOUR,DDREGISTER.MOIS,DDREGISTER.ANNEE};

MODES={8:'AUTO',36:'TEMP JOUR',34:'TEMP NUIT',4:'PERM JOUR',2:'PERM NUIT',1:'ANTIGEL'};
HOT_WATER_MODES={0:'AUTO',0x50:'TEMP',0x10:'PERM'};

#This class allows to read data from Diematic Delta and m Delta regulators with the help of a RS485/TCPIP converter
#The regulator is always the bus master: it writes its registers to interfaceAddress, which acknowledges them.
#This is a read only version (no support to update boiler settings)
class DiematicDeltaPanel(Diematic):
	#without any valid data during this delay (s), values are declared unavailable
	VALIDITY_TIME=120;
	#period (s) of the report written in the log while no data is received
	REPORT_PERIOD=30;

	def __init__(self,ip,port,regulatorAddress,interfaceAddress,boilerTimezone='',syncTime=False):
		super().__init__(ip,port,0,interfaceAddress,boilerTimezone,syncTime)

	#value of a register, None if it has not been received or if the regulator declares it unused
	def reg(self,address):
		value=self.registers.get(address);
		if (value is None) or (value==0xFFFF):
			return(None);
		return((value & 0xFF) if address in BYTE_REGISTERS else value);

	def temperature(self,address):
		value=self.reg(address);
		return(None if value is None else self.float10(value));

	#first available register of a list, masked
	def bits(self,addresses,mask):
		for address in addresses:
			value=self.reg(address);
			if value is not None:
				return(value & mask);
		return(None);

	def flag(self,addresses,mask):
		value=self.bits(addresses,mask);
		return(None if value is None else int(value!=0));

	def mode(self,address,mask,table):
		value=self.bits([address],mask);
		return(None if value is None else table.get(value,'Code '+str(value)));

	#counters are coded on 2 registers, the first one being displayed in hex
	def counter(self,regDix,regUnit):
		dix,unit=self.reg(regDix),self.reg(regUnit);
		if (dix is None) or (unit is None):
			return(None);
		try:
			return(int(f"{dix:x}")*10+unit);
		except ValueError:
			return(None);

	def boilerDate(self):
		values=[self.reg(r) for r in (DDREGISTER.ANNEE,DDREGISTER.MOIS,DDREGISTER.JOUR,DDREGISTER.HEURE,DDREGISTER.MINUTE)];
		if None in values:
			return(None);
		try:
			date=datetime.datetime(values[0]+2000,*values[1:]);
		except ValueError as exc:
			self.logger.warning('Invalid boiler date: '+str(exc));
			return(None);
		return(self.tzinfo.localize(date) if self.tzinfo is not None else date.astimezone());

	def refreshAttributes(self):
		BASE=[DDREGISTER.BASE_ECS,BASE_ECS_DELTA];
		OPTIONS=[DDREGISTER.OPTIONS_B_C,OPTIONS_B_C_DELTA];

		self.availability=True;
		self._datetime=self.boilerDate();
		self.release=self.reg(DDREGISTER.CTRL);
		self.extTemp=self.temperature(DDREGISTER.TEMP_EXT);
		self.temp=self.temperature(DDREGISTER.TEMP_CHAUD);
		self.targetTemp=self.temperature(TEMP_CHAUD_CALC);
		self.smokeTemp=self.reg(SMOKE_TEMP_DELTA);
		stages=self.bits(BASE,0x0C);
		self.burnerStages=None if stages is None else bin(stages).count('1');
		self.burnerStatus=self.flag(BASE,0x0C);
		self.burnerAlarm=self.flag(BASE,0x40);
		self.sensorFaults=self.reg(SENSOR_FAULTS);
		self._nbImpuls=self.counter(DDREGISTER.NB_IMPULS_DIX,DDREGISTER.NB_IMPULS_UNIT);
		self._fctBrul=self.counter(DDREGISTER.FCT_BRUL_DIX,DDREGISTER.FCT_BRUL_UNIT);
		self.nbImpuls2=self.counter(*NB_IMPULS_2);
		self.fctBrul2=self.counter(*FCT_BRUL_2);

		#hotwater
		self.hotWaterPump=self.flag(BASE,0x20);
		self.hotWaterTemp=self.temperature(DDREGISTER.TEMP_ECS);
		self._hotWaterMode=self.mode(DDREGISTER.MODE_A,0x50,HOT_WATER_MODES);
		self._hotWaterDayTargetTemp=self.temperature(DDREGISTER.CONS_ECS);
		self._hotWaterNightTargetTemp=self.temperature(DDREGISTER.CONS_ECS_NUIT);

		if self.forceCircuitA:
			self.zoneATemp=self.temperature(DDREGISTER.TEMP_AMB_A);
			self._zoneAMode=self.mode(DDREGISTER.MODE_A,0x2F,MODES);
			self.zoneAPump=self.flag(BASE,0x10);
			self.zoneATargetTemp=self.temperature(DDREGISTER.TCALC_A);
			self._zoneADayTargetTemp=self.temperature(DDREGISTER.CONS_JOUR_A);
			self._zoneANightTargetTemp=self.temperature(DDREGISTER.CONS_NUIT_A);
			self._zoneAAntiiceTargetTemp=self.temperature(DDREGISTER.CONS_ANTIGEL_A);
		if self.forceCircuitB:
			self.zoneBTemp=self.temperature(DDREGISTER.TEMP_AMB_B);
			self._zoneBMode=self.mode(DDREGISTER.MODE_B,0x2F,MODES);
			self.zoneBPump=self.flag(OPTIONS,0x10);
			self.zoneBTargetTemp=self.temperature(DDREGISTER.TCALC_B);
			self.zoneBDepartureTemp=self.temperature(DDREGISTER.TEMP_DEP_B);
			self._zoneBDayTargetTemp=self.temperature(DDREGISTER.CONS_JOUR_B);
			self._zoneBNightTargetTemp=self.temperature(DDREGISTER.CONS_NUIT_B);
			self._zoneBAntiiceTargetTemp=self.temperature(DDREGISTER.CONS_ANTIGEL_B);
		if self.forceCircuitC:
			self.zoneCTemp=self.temperature(DDREGISTER.TEMP_AMB_C);
			self._zoneCMode=self.mode(DDREGISTER.MODE_C,0x2F,MODES);
			self.zoneCPump=self.flag(OPTIONS,0x20);
			self.zoneCTargetTemp=self.temperature(DDREGISTER.TCALC_C);
			self.zoneCDepartureTemp=self.temperature(DDREGISTER.TEMP_DEP_C);
			self._zoneCDayTargetTemp=self.temperature(DDREGISTER.CONS_JOUR_C);
			self._zoneCNightTargetTemp=self.temperature(DDREGISTER.CONS_NUIT_C);
			self._zoneCAntiiceTargetTemp=self.temperature(DDREGISTER.CONS_ANTIGEL_C);

		self.updateCallback();

#modbus loop, shall run in a specific thread. Registers are received from the Diematic regulator
	def loop(self):
		bus=self.modBusInterface;
		try:
			self.run=True;
			self.registers=dict();
			knownBlocks=set();
			lastData=lastReport=time.time();
			while self.run:
				for frame in bus.slaveFrames(self.interfaceAddress):
					if not frame.data:
						continue;
					if not self.availability:
						self.logger.warning('Diematic Delta : données reçues de la chaudière');
					lastData=time.time();
					self.registers.update(frame.data);
					#raw values of each new block, to check an unknown model
					block=(frame.regAddress,frame.regNb);
					if block not in knownBlocks:
						knownBlocks.add(block);
						self.logger.warning('Registres bruts : '+str(frame.data));
					self.refreshAttributes();

				now=time.time();
				if (now-lastData>self.VALIDITY_TIME) and self.availability:
					self.logger.error('Plus de données de la chaudière depuis '+str(self.VALIDITY_TIME)+' s');
					self.registers=dict();
					self.initAttributes();
					self.updateCallback();
				if (now-lastData>self.REPORT_PERIOD) and (now-lastReport>self.REPORT_PERIOD):
					lastReport=now;
					self.logger.warning(bus.report());
			self.logger.critical('Modbus Thread stopped');
		except BaseException as exc:
			self.logger.exception(exc)

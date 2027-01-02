#!/usr/bin/env python
# -*- coding: utf-8 -*-

import logging,json

#This class allow to interface with Home Assistant through the MQTT Discovery Protocol
class Hassio:

	def __init__(self,mqttClient,topicRoot,clientId,discovery_prefix):
		
		#logger
		self.logger = logging.getLogger(__name__);
		#attribute init
		self.availabilityTopic=None;
		#read only regulator: settings are shown as sensors, and commands are removed
		self.readOnly=False;
		#mqttClient instance ref saving
		self.mqtt=mqttClient;
		self.topicRoot=topicRoot;
		self.clientId=clientId;
		self.discovery_prefix=discovery_prefix;
		self.device = {
			"identifiers": [""],
			"manufacturer": "",
			"name": ""
		}
		
	def setDevice(self,manufacturer,name,id):
		self.device = {
			"identifiers": id,
			"manufacturer": manufacturer,
			"name": name
		}
	
	def availabilityInfo(self,shortTopic,payload_available,payload_not_available):
		#availability info saving
		
		self.availabilityTopic=self.topicRoot+'/'+shortTopic;
		self.payload_available=payload_available;
		self.payload_not_available=payload_not_available;
	
	def addSensor(self,object_id,name,deviceClass,shortStateTopic,valueTemplate,unit_of_measurement,category=None,shortAttributesTopic=None):
		#build discovery topic
		discoveryTopic=self.discovery_prefix+'/sensor/'+self.clientId+'/'+object_id+'/config';
		#build discovery message payload
		payload={"name":name};
		payload["default_entity_id"]='sensor.chaudiere_'+object_id;
		payload["unique_id"]=self.clientId+'.'+object_id;
		if (deviceClass is not None):
			payload["device_class"]=deviceClass;
		payload["state_topic"]=self.topicRoot+'/'+shortStateTopic;
		if (valueTemplate is not None):
			payload["value_template"]=valueTemplate;
		if (category is not None):
			payload["entity_category"]=category;
		if (shortAttributesTopic is not None):
			payload["json_attributes_topic"]=self.topicRoot+'/'+shortAttributesTopic;
		payload["availability_topic"]=self.availabilityTopic;
		payload["payload_available"]=self.payload_available;
		payload["payload_not_available"]=self.payload_not_available;
		if (unit_of_measurement is not None):
			payload["unit_of_measurement"]=unit_of_measurement;
		payload['device'] = self.device
		#send discovery message
		self.mqtt.publish(discoveryTopic,json.dumps(payload),1,False);

	def addBinarySensor(self,object_id,name,deviceClass,shortStateTopic,payload_on,payload_off):
		#build discovery topic
		discoveryTopic=self.discovery_prefix+'/binary_sensor/'+self.clientId+'/'+object_id+'/config';
		#build discovery message payload
		payload={"name":name};
		payload["default_entity_id"]='binary_sensor.chaudiere_'+object_id;
		payload["unique_id"]=self.clientId+'.'+object_id;
		if (deviceClass is not None):
			payload["device_class"]=deviceClass;
		payload["state_topic"]=self.topicRoot+'/'+shortStateTopic;
		payload["payload_on"]=payload_on;
		payload["payload_off"]=payload_off;
		payload["availability_topic"]=self.availabilityTopic;
		payload["payload_available"]=self.payload_available;
		payload["payload_not_available"]=self.payload_not_available;
		payload['device'] = self.device
		#send discovery message
		self.mqtt.publish(discoveryTopic,json.dumps(payload),1,False);
	
	def addNumber(self,object_id,name,shortStateTopic,shortCommandTopic,min,max,step,unit_of_measurement):
		#build discovery topic
		discoveryTopic=self.discovery_prefix+'/number/'+self.clientId+'/'+object_id+'/config';
		if self.readOnly:
			self.mqtt.publish(discoveryTopic,'',1,False);
			self.addSensor(object_id,name,'temperature',shortStateTopic,None,unit_of_measurement);
			return;
		#build discovery message payload
		payload={"name":name};
		payload["default_entity_id"]='number.chaudiere_'+object_id;
		payload["unique_id"]=self.clientId+'.'+object_id;
		payload["state_topic"]=self.topicRoot+'/'+shortStateTopic;
		payload["command_topic"]=self.topicRoot+'/'+shortCommandTopic;
		payload["availability_topic"]=self.availabilityTopic;
		payload["payload_available"]=self.payload_available;
		payload["payload_not_available"]=self.payload_not_available;
		payload["qos"]=2;
		payload["min"]=min;
		payload["max"]=max;
		payload["step"]=step;
		if (unit_of_measurement is not None):
			payload["unit_of_measurement"]=unit_of_measurement;
		payload['device'] = self.device
		#send discovery message
		self.mqtt.publish(discoveryTopic,json.dumps(payload),1,False);
		
	#setting of a Diematic Delta: shown only if writing is enabled
	def addSetting(self,object_id,name,shortTopic,min,max,step,unit_of_measurement,enabled):
		discoveryTopic=self.discovery_prefix+'/number/'+self.clientId+'/'+object_id+'/config';
		if not enabled:
			self.mqtt.publish(discoveryTopic,'',1,False);
			return;
		payload={"name":name};
		payload["default_entity_id"]='number.chaudiere_'+object_id;
		payload["unique_id"]=self.clientId+'.'+object_id;
		payload["entity_category"]='config';
		payload["state_topic"]=self.topicRoot+'/'+shortTopic;
		payload["command_topic"]=self.topicRoot+'/'+shortTopic+'/set';
		payload["availability_topic"]=self.availabilityTopic;
		payload["payload_available"]=self.payload_available;
		payload["payload_not_available"]=self.payload_not_available;
		payload["qos"]=2;
		payload["mode"]='box';
		payload["min"]=min;
		payload["max"]=max;
		payload["step"]=step;
		if (unit_of_measurement is not None):
			payload["unit_of_measurement"]=unit_of_measurement;
		payload['device'] = self.device
		self.mqtt.publish(discoveryTopic,json.dumps(payload),1,False);

	def addSelect(self,object_id,name,shortStateTopic,shortCommandTopic,options):
		#build discovery topic
		discoveryTopic=self.discovery_prefix+'/select/'+self.clientId+'/'+object_id+'/config';
		if self.readOnly:
			self.mqtt.publish(discoveryTopic,'',1,False);
			return;
		#build discovery message payload
		payload={"name":name};
		payload["default_entity_id"]='select.chaudiere_'+object_id;
		payload["unique_id"]=self.clientId+'.'+object_id;
		payload["state_topic"]=self.topicRoot+'/'+shortStateTopic;
		payload["command_topic"]=self.topicRoot+'/'+shortCommandTopic;
		payload["availability_topic"]=self.availabilityTopic;
		payload["payload_available"]=self.payload_available;
		payload["payload_not_available"]=self.payload_not_available;
		payload["qos"]=2;
		payload["options"]=options;
		payload['device'] = self.device
		#send discovery message
		self.mqtt.publish(discoveryTopic,json.dumps(payload),1,False);	

	def addSwitch(self,object_id,name,shortStateTopic,shortCommandTopic,payload_off,payload_on):
		#build discovery topic
		discoveryTopic=self.discovery_prefix+'/switch/'+self.clientId+'/'+object_id+'/config';
		if self.readOnly:
			self.mqtt.publish(discoveryTopic,'',1,False);
			return;
		#build discovery message payload
		payload={"name":name};
		payload["default_entity_id"]='switch.chaudiere_'+object_id;
		payload["unique_id"]=self.clientId+'.'+object_id;
		if (shortStateTopic is not None):
			payload["state_topic"]=self.topicRoot+'/'+shortStateTopic;
		payload["command_topic"]=self.topicRoot+'/'+shortCommandTopic;
		payload["availability_topic"]=self.availabilityTopic;
		payload["payload_available"]=self.payload_available;
		payload["payload_not_available"]=self.payload_not_available;
		payload["payload_off"]=payload_off;
		payload["payload_on"]=payload_on;		
		payload["qos"]=2;
		payload['device'] = self.device
		#send discovery message
		self.mqtt.publish(discoveryTopic,json.dumps(payload),1,False);		


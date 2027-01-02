#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Registers of the Diematic Delta / m Delta, from the De Dietrich table (pages P1 to P5, registers 1 to 472).

TABLE: register -> (label, kind, minimum, maximum, unit, note)
  kind: 'temp' signed value in tenths, 'num' signed value, 'byte' low byte, 'byte10' low byte in tenths,
        'bcd' counter in tens, 'bcdbyte' low byte in BCD, 'bits' low byte as 8 bits, 'hex', 'slot' 16 half hours,
        or a dict of labels for the low byte. Minimum and maximum apply to the raw value without its sign bit.
SETTINGS: key -> (register, label, min, max, step, scale, unit). Limits are narrower than the boiler ones.
"""
YESNO={0:'Non',1:'Oui'};
CIRCUIT={0:'ECS',1:'Chauffage',2:'Auxiliaire'};
PROGRAM={0:'P1',1:'P2',2:'P3',3:'P4'};
STOP={0:'Aucun',1:'Tout',2:'ABC',3:'AB',4:'BC',5:'AB + ECS',6:'BC + ECS',7:'A',8:'B',9:'C'};
DAYS=('lundi','mardi','mercredi','jeudi','vendredi','samedi','dimanche');
WEEKDAY={i+1:day.capitalize() for i,day in enumerate(DAYS)};
LANGUAGE={0:'Français',1:'Allemand',2:'Anglais',3:'Néerlandais',4:'Espagnol'};
UNKNOWN='sens non décrit dans la table';
BITS='bits décrits dans un tableau à part, absent de la table';

TABLE=dict();

def add(register,label,kind='hex',low=None,high=None,unit=None,note=None):
	TABLE[register]=(label,kind,low,high,unit,note);

def temp(register,label,low=None,high=None,note=None,unit='°C'):
	add(register,label,'temp',low,high,unit,note);

def build():
	#---- P1
	add(1,'Page et esclave P1');
	add(2,"Nombre d'esclaves du bus",'byte',1,32);
	add(3,'Contrôle mémoire CTRL','num',0,9999);
	add(4,'Horloge heure','byte',0,24,'h');
	add(5,'Horloge minute','byte',0,59,'min');
	add(6,'Horloge jour',WEEKDAY);
	temp(7,'Température extérieure',-500,1500);
	temp(8,'Seuil été/hiver',150,305,'30.5 = inactif');
	temp(9,'Hors gel extérieur',-80,100);
	add(10,'Logique pompes la nuit',{0:'Arrêt',1:'Abaissement'});
	add(11,'Temporisation pompe chauffage','byte',0,15,'min');
	add(12,'Auto-adaptation',YESNO);
	add(13,'Jours antigel restants','byte',0,99,'d');
	for base,c in ((14,'A'),(23,'B'),(35,'C')):
		temp(base,'Consigne jour '+c,100,900);
		temp(base+1,'Consigne nuit '+c,50,900);
		add(base+2,'Consigne antigel '+c,'byte10',5,200,'°C');
		add(base+3,'Dérogation '+c,'bits',note=BITS);
		temp(base+4,'Température ambiante '+c,0,400);
		add(base+5,'Influence ambiance '+c,'byte',0,10);
		add(base+6,'Pente '+c,'byte10',0,40);
	temp(21,'Température calculée A');
	add(22,'Numéro commande à distance A','byte',70,90);
	for base,c in ((30,'B'),(42,'C')):
		temp(base,'Départ mini '+c,100,300);
		temp(base+1,'Départ maxi '+c,500,950);
		temp(base+2,'Température calculée '+c);
		temp(base+3,'Température départ '+c,0,1500);
		add(base+4,'Numéro commande à distance '+c,'byte',70,90);
	for n in range(2,11):
		temp(45+n,f'Température chaudière {n}',0,1500);
	add(56,'Sens Vario',note=UNKNOWN);
	add(57,"Nombre d'allures chaudières 4 à 7",note='2 bits par chaudière');
	add(58,"Nombre d'allures chaudières 8 à 10",note='2 bits par chaudière');
	temp(59,'Consigne ballon jour',100,800);
	add(60,'Mode ECS',{0:'Priorité totale',1:'Priorité relative',2:'Non prioritaire'});
	add(61,'Temporisation pompe ECS','byte',0,15,'min');
	temp(62,'Température ballon',0,1500);
	add(63,'Permutation chaudières','byte',0,10,note='0 = automatique');
	add(64,'Chaudière pilote','byte',1,10);
	for n in range(1,4):
		add(64+n,f"Nombre d'allures chaudière {n}",'byte',0,3);
	temp(68,'Température mini départ jour (TPC J)',150,900,'15.0 = inactif');
	temp(69,'Température mini départ nuit (TPC N)',150,900,'15.0 = inactif');
	temp(70,'Chaudière mini',300,500);
	temp(71,'Chaudière maxi',500,950);
	temp(72,'Différentiel A',40,100,unit='K');
	temp(73,'Différentiel B',40,100,unit='K');
	temp(74,'Température calculée chaudière');
	temp(75,'Température chaudière',0,1500);
	add(76,'Température fumées','num',0,500,'°C');
	def counters(tens,units,boilers):
		for i,(n,stage) in enumerate((n,stage) for n in boilers for stage in (1,2)):
			for k,(label,unit) in enumerate((('Impulsions',None),('Heures','h'))):
				name=f'{label} brûleur {n} allure {stage}';
				add(tens+2*i+k,name+' (dizaines)','bcd',None,None,unit);
				add(units+2*i+k,name+' (unités)','num',0,9,unit);
	counters(77,251,(1,2,3));
	add(89,'Entrées/sorties base et ECS','bits',note=BITS);
	add(90,'Entrées/sorties options B et C','bits',note=BITS);
	add(91,'Entrées/sorties terminal 2','bits',note=BITS);
	add(92,'Entrées/sorties terminal 3','bits',note=BITS);
	add(93,'Entrées/sorties option D','bits',note=BITS);
	add(94,'Télécommande 1','bits',note=BITS);
	add(95,'Télécommande 2','bits',note=BITS);
	temp(96,'Consigne ballon nuit',100,800);
	add(97,'Erreurs du bus (dizaines)',note='codage non précisé');
	add(98,'Erreurs du bus (unités)','byte',0,9);
	add(99,'Heures du bus (dizaines)',note='codage non précisé');
	add(100,'Heures du bus (unités)','byte',0,9);
	add(101,'Verrou AUTEL','bits',note=BITS);
	temp(102,'Température extérieure moyenne',-500,1500);
	add(103,'Allure en cours','num',0,6);
	for n,c in enumerate('ABC'):
		temp(104+n,'Rapport cyclique vanne '+c,-10,10,unit=None);
	add(107,'Registre 107',note=UNKNOWN);
	add(108,'Date jour','byte',1,31);
	add(109,'Date mois','byte',1,12);
	add(110,'Date année','byte',0,99);
	add(111,'Horloge secondes','byte',0,59,'s');
	add(112,'Affichage dérogation',note=UNKNOWN);
	add(113,'Température fumées instantanée','num',0,500,'°C');
	add(114,'Présence commandes à distance','bits',note=BITS);
	add(115,'Dérogations automatiques','bits',note=BITS);
	add(116,'Défaut sondes','bits',note=BITS);
	temp(117,'Température départ A',0,1500);
	temp(118,'Température extérieure A',-500,1500);
	temp(119,'Température extérieure B',-500,1500);
	add(120,"Nombre d'allures ECS",'byte',0,20);
	temp(121,'Consigne chaudière en charge ECS',500,950);
	temp(122,'Température primaire GTB',150,900,'15.0 = inactif');
	add(123,'Débit primaire GTB',{0:'Normal',0xA9:'Débit'});
	#---- P2
	add(124,'Page et esclave P2');
	add(125,'Esclave forcé','byte',10,99);
	for start,name in SCHEDULES.values():
		for d,day in enumerate(DAYS):
			for k in range(3):
				add(start+3*d+k,f'{name} {day} {8*k}-{8*k+8} h','slot',k);
	for n,c in enumerate('ABC'):
		add(231+n,'Programme en service '+c,PROGRAM);
	add(234,'Programme en service (4e)',PROGRAM,note='libellé A répété dans la table, circuit à confirmer');
	for n in range(1,11):
		add(234+n,f'Arrêt {n} circuits',STOP);
	add(245,'Registre 245',note=UNKNOWN);
	add(246,'Registre 246',note=UNKNOWN);
	#---- P3
	for n,c in enumerate('ABC'):
		temp(247+n,'Décalage adaptation '+c,-200,200,unit='K');
		temp(275+n,'Calibrage ambiance '+c,-50,50,unit='K');
		add(282+n,'Anticipation '+c,'byte10',0,101,note='10.1 = inactif');
	add(250,'Registre 250',note=UNKNOWN);
	add(263,'Langue',LANGUAGE);
	add(264,'Inertie bâtiment','byte',0,10);
	add(265,"Type d'installation",'byte',1,2);
	add(266,'Largeur de bande vannes','byte10',40,160,'K');
	add(267,'Ecart chaudière/vannes','byte10',0,160,'K');
	add(268,'Anti-légionelles',YESNO);
	add(269,'Fonctionnement mini brûleur','byte',0,4,'min');
	add(270,'Registre 270',note=UNKNOWN);
	add(271,'Temporisation brûleur','byte',0,10,'min');
	add(272,'Temporisation pompe chaudière','byte',1,30,'min');
	add(273,'Délestage chaudière',YESNO);
	temp(274,'Calibrage sonde extérieure',-50,50,unit='K');
	add(278,'Type circuit C',CIRCUIT);
	add(279,'Début programme annuel jour','byte',1,31);
	add(280,'Début programme annuel mois','byte',1,12);
	add(281,"Heure d'été automatique",YESNO);
	temp(285,'Température extérieure moyenne A',-500,1500);
	temp(286,'Température extérieure moyenne B',-500,1500);
	temp(287,'Calibrage extérieur A',-50,50,unit='K');
	temp(288,'Calibrage extérieur B',-50,50,unit='K');
	for register,label in ((289,'jour A'),(290,'nuit A'),(291,'jour B'),(292,'nuit B'),(358,'jour C'),(359,'nuit C')):
		temp(register,'Température mini départ '+label,150,900,'15.0 = inactif');
	add(293,'Mode maître',YESNO);
	add(294,'Numéro module VM','byte',20,39);
	temp(295,'Calibrage horloge (min/mois)',-25,50,unit=None);
	add(296,'Type circuit A',CIRCUIT);
	add(297,'Type circuit B',CIRCUIT);
	temp(298,'Départ mini A',100,300);
	temp(299,'Départ maxi A',500,950);
	add(300,'Contrôle CDI','num',0,9999);
	add(301,'ECS bi-énergie',{0:'Chaudière',1:'Electrique'});
	add(302,'Chaudière combustible solide',YESNO);
	add(303,'Type circuit auxiliaire',{0:'Boucle ECS',1:'Piscine',2:'Auxiliaire'});
	for register,label in ((304,'Défaut ventilateur'),(305,'Vitesse maxi ventilateur'),(306,'Largeur bande brûleur'),(307,'Vitesse ventilateur')):
		add(register,label,note=UNKNOWN);
	add(308,'Type chaudière',note='normale ou SBK, codes non précisés');
	for n in range(1,11):
		for k,label in enumerate(('début jour','début mois','fin jour','fin mois')):
			add(305+4*n+k,f'Arrêt {n} {label}','bcdbyte',1,12 if k%2 else 31);
	for n in range(2,11):
		add(347+n,f'Température fumées chaudière {n}','num',0,500,'°C');
		add(359+n,f'Contrôle mémoire K{n}','num',0,9999);
	add(360,'Type circuit C (2e)',CIRCUIT,note='déjà donné par le registre 278');
	#---- P4, m Delta only
	counters(370,398,range(4,11));
	temp(426,'Ecart vannes SGRI',0,160,unit='K');
	for n,label in enumerate(('base et ECS','options B et C','terminal 2','terminal 3','options D')):
		add(427+n,'Cascade entrées/sorties '+label,note=BITS);
	add(432,'Cascade télécommande 1',note=BITS);
	add(433,'Cascade télécommande 2',note=BITS);
	add(434,'Cascade dérogations',note='libellé incertain : dérogation analogique ou automatique');
	add(435,'Cascade défaut sondes',note=BITS);
	temp(436,'Cascade température calculée chaudière');
	add(437,'Débit chaudières',{0:'Normal',0xA9:'Débit'});
	temp(438,'Largeur de bande chaudières',100,300,unit='K');
	for base,rank,kind,high in ((439,'unités','num',9),(445,'dizaines','bcd',None)):
		for k,label in enumerate(('Heures brûleur X allure 1','Impulsions brûleur X allure 1','Heures brûleur X allure 2','Impulsions brûleur X allure 2')):
			add(base+k,f'{label} ({rank})',kind,None if high is None else 0,high,'h' if k%2==0 else None,'X = chaudière non précisée');
	temp(443,'Température chaudière X',150,1100,'X = chaudière non précisée');
	add(444,'Température fumées X','num',0,500,'°C','X = chaudière non précisée');
	add(449,'Contrôle mémoire K X','num',0,9999,note='X = chaudière non précisée');
	#---- P5, m Delta only
	add(450,'Chaudière à condensation',note='codes non précisés');
	temp(451,"Courant d'ionisation",0,500,unit='µA');
	temp(452,'DPSM température chaudière',0,1500);
	temp(453,'DPSM température retour',0,1500);
	temp(454,'DPSM température fumées',0,1500);
	add(455,'DPSM vitesse ventilateur','num',0,10000,'rpm');
	temp(456,'DPSM pression',0,100,unit='bar');
	add(457,'DPSM type chaudière',note='tableau D2 absent de la table');
	add(458,'DPSM consigne MLI','num',0,100,'%');
	temp(459,'DPSM température ECS',0,1500);
	temp(460,'DPSM consigne Delta',0,1500);
	temp(461,'DPSM température Delta',0,1500);
	temp(462,'DPSM température calculée chaudière',0,1500);
	add(463,'DPSM puissance pompe','num',0,100,'%');
	add(464,'DPSM entrées/sorties',note=BITS);
	add(465,'DPSM alarme',note='tableau D3 absent de la table');
	add(466,'Cascade entrées/sorties',note=BITS);
	temp(467,'Température solaire',-500,1500);
	temp(468,'Température ballon solaire',0,1500);
	add(469,'Rapport MLI du bus','num',0,100,'%');
	temp(470,'Température extérieure du bus',-500,1500);
	temp(471,'Puissance instantanée',0,1000,unit='kW');
	temp(472,'Puissance instantanée moyenne',0,1000,unit='kW');

#weekly schedules: 21 registers each, 3 words a day, 1 bit for each half hour, first bit = 0 h
SCHEDULES={'a':(126,'Horaires A'),'b':(147,'Horaires B'),'c':(168,'Horaires C'),'ecs':(189,'Horaires ECS'),'aux':(210,'Horaires Auxiliaire')};

build();
TABLE=dict(sorted(TABLE.items()));

#hot water never goes under 55 °C (legionella)
SETTINGS={
	'ecs_jour':(59,'Réglage ECS Jour',55,65,1,10,'°C'),
	'ecs_nuit':(96,'Réglage ECS Nuit',55,65,1,10,'°C'),
	'chaudiere_min':(70,'Réglage Chaudière Mini',30,50,5,10,'°C'),
	'chaudiere_max':(71,'Réglage Chaudière Maxi',75,85,5,10,'°C'),
	'b_jour':(23,'Réglage Ambiance Jour B',15,25,0.5,10,'°C'),
	'b_nuit':(24,'Réglage Ambiance Nuit B',10,22,0.5,10,'°C'),
	'b_pente':(29,'Réglage Pente B',0.3,2.0,0.1,10,None),
	'b_min':(30,'Réglage Départ Mini B',10,30,5,10,'°C'),
	'b_max':(31,'Réglage Départ Maxi B',50,80,5,10,'°C'),
};


def schedule(words):
	"""Day periods of 3 words, for instance '07:00-20:00'."""
	bits=''.join(f'{w:016b}' for w in words)+'0';
	periods=[];
	start=None;
	for i,bit in enumerate(bits):
		if (bit=='1') and (start is None):
			start=i;
		elif (bit=='0') and (start is not None):
			periods.append(f'{start//2:02d}:{start%2*30:02d}-{i//2:02d}:{i%2*30:02d}');
			start=None;
	return(', '.join(periods) or 'aucune');


#states of a register
OK='lu';
DOUBT='lu, sens à confirmer';
MISSING='non envoyé par la chaudière';
EMPTY='envoyé vide';
RANGE='hors des limites de la table';

def decode(register,raw):
	"""Return (value or None, state) of a register of TABLE. A doubtful value is never returned as a good one."""
	label,kind,low,high,unit,note=TABLE[register];
	if raw is None:
		return(None,MISSING);
	if kind=='slot':
		bits=f'{raw:016b}0';
		periods=[];
		start=None;
		for i,bit in enumerate(bits):
			if (bit=='1') and (start is None):
				start=i;
			elif (bit=='0') and (start is not None):
				periods.append('-'.join(f'{8*low+h//2:02d}:{h%2*30:02d}' for h in (start,i)));
				start=None;
		return(', '.join(periods) or 'aucune',OK);
	if raw==0xFFFF:
		return(None,EMPTY);
	if kind=='hex':
		return(f'0x{raw:04X}',DOUBT if note else OK);
	byte=raw & 0xFF;
	if kind=='bits':
		return(f'{byte:08b}',DOUBT);
	if isinstance(kind,dict):
		return((kind[byte],OK) if byte in kind else (None,RANGE));
	if kind in ('bcd','bcdbyte'):
		digits=f'{raw:04X}' if kind=='bcd' else f'{byte:02X}';
		if not digits.isdecimal():
			return(None,RANGE);
		value=int(digits);
		if (kind=='bcdbyte') and not (low<=value<=high):
			return(None,RANGE);
		return(str(10*value if kind=='bcd' else value),DOUBT if note else OK);
	value=byte if kind in ('byte','byte10') else (-(raw & 0x7FFF) if raw & 0x8000 else raw);
	if ((low is not None) and (value<low)) or ((high is not None) and (value>high)):
		return(None,RANGE);
	doubt=(note is not None) and ('non précisé' in note);
	return(f'{value/10:.1f}' if kind in ('temp','byte10') else str(value),DOUBT if doubt else OK);


def ranges(registers):
	"""Short text of a sorted list of registers, for instance '1-3, 7'."""
	groups=[];
	for register in registers:
		if groups and (groups[-1][1]==register-1):
			groups[-1][1]=register;
		else:
			groups.append([register,register]);
	return(', '.join(str(a) if a==b else f'{a}-{b}' for a,b in groups));

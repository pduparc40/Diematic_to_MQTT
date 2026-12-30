# Diematic to MQTT

Relie une chaudière De Dietrich à régulation **Diematic-m Delta** (ou Diematic 3) à Home Assistant, à travers une passerelle RS485 vers réseau et un broker MQTT.

Le code du dossier `app/` vient de [Benoit3/Diematic_to_MQTT](https://github.com/Benoit3/Diematic_to_MQTT) (licence MIT, commit 076d40d).

**État : la lecture d'une Delta a été essayée avec une chaudière simulée, pas encore sur une vraie chaudière.**

## Installation

1. Dans Home Assistant, ouvrir la boutique d'applications (add-ons), menu ⋮, puis « Dépôts ».
2. Ajouter `https://github.com/pduparc40/Diematic_to_MQTT`.
3. Installer « Diematic to MQTT », puis remplir `modbus_ip` dans l'onglet Configuration avant de démarrer.

Ne pas faire tourner deux copies de cet add-on en même temps : elles se disputeraient la passerelle et le broker.

## Passerelle RS485

Essayé avec le protocole d'une USR-TCP232-306 : mode TCP Server, port 20108, 9600 bauds, 8 bits, sans parité, 1 bit de stop.

## Réglages

| Option | Rôle |
|---|---|
| `modbus_ip`, `modbus_port` | Adresse de la passerelle. Seul `modbus_ip` est obligatoire. |
| `regulateur` | `DiematicDelta` par défaut, sinon `Diematic3` ou `Diematic4`. |
| `enable_circuit_a`, `_b`, `_c` | Affiche un circuit même sans sonde d'ambiance. |
| `time_sync` | Met la chaudière à l'heure. Sans effet sur une Delta. |
| `mqtt_host`, `mqtt_port`, `mqtt_user`, `mqtt_password` | À remplir seulement si le broker n'est pas l'add-on Mosquitto. |

## Ce que fait le mode Delta

Une Delta est toujours maître du bus : elle écrit elle-même ses valeurs à l'adresse 0x32. L'add-on les reçoit, les acquitte et les publie.

- Il est en **lecture seule** : aucune commande n'est affichée dans Home Assistant.
- Il publie les températures, les consignes et les modes en place, les pompes, les alarmes, les deux allures du brûleur et leurs compteurs.
- Une valeur que la chaudière n'envoie pas reste vide.
- Tant que rien d'utilisable n'arrive, un rapport du bus est écrit dans le journal toutes les 30 secondes, pour aider au premier branchement.

Les programmes horaires ne sont ni lus ni modifiés.

## Changements par rapport au code d'origine

- mode Delta réécrit, avec les deux allures et leurs compteurs ;
- entités visibles dès la connexion au broker, sans redémarrer Home Assistant, et nommées `chaudiere_…` ;
- `time_sync: false` désactive vraiment la mise à l'heure ;
- température calculée et température de départ du circuit B ajoutées ;
- une date invalide ou une coupure de la passerelle n'arrête plus la lecture : l'add-on se relance après 30 s.

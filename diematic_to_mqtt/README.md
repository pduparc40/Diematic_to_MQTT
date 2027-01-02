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
| `autoriser_ecriture` | `false` par défaut. Delta seulement : affiche les réglages modifiables. Voir plus bas. |
| `enable_circuit_a`, `_b`, `_c` | Affiche un circuit même sans sonde d'ambiance. |
| `time_sync` | Met la chaudière à l'heure. Sans effet sur une Delta. |
| `mqtt_host`, `mqtt_port`, `mqtt_user`, `mqtt_password` | À remplir seulement si le broker n'est pas l'add-on Mosquitto. |

## Ce que fait le mode Delta

Une Delta est toujours maître du bus : elle écrit elle-même ses valeurs à l'adresse 0x32. L'add-on les reçoit, les acquitte et les publie.

- Il publie les températures, les consignes et les modes en place, les pompes, les alarmes, les deux allures du brûleur et leurs compteurs.
- Il publie aussi **toute la table Modbus**, registres 1 à 472 (pages P1 à P5), une entité par registre : `sensor.chaudiere_r001` à `sensor.chaudiere_r472`.
- Les horaires de la semaine sont lus en clair pour les circuits A, B, C, l'eau chaude et l'auxiliaire.
- Tant que rien d'utilisable n'arrive, un rapport du bus est écrit dans le journal toutes les 30 secondes, pour aider au premier branchement.

### État d'un registre

Chaque entité de la table porte un attribut `etat`, avec la valeur brute :

| `etat` | Valeur affichée |
|---|---|
| lu | la valeur, décodée selon la table |
| lu, sens à confirmer | le code, sans interprétation |
| envoyé vide | inconnu (0xFFFF) |
| hors des limites de la table | inconnu, la valeur brute reste en attribut |
| non envoyé par la chaudière | inconnu |

L'entité « Registres Reçus » donne le bilan. Un horaire jamais rempli (0xFFFF) se lit comme un jour complet, la table ne permet pas de les distinguer.

### Écriture, à essayer avec prudence

**L'écriture n'a été essayée qu'avec une chaudière simulée.** Elle est désactivée par défaut et n'empêche jamais la lecture.

Avec `autoriser_ecriture: true`, ces réglages apparaissent : eau chaude jour et nuit (55 à 65 °C, jamais moins à cause des légionelles), chaudière mini et maxi, ambiance jour et nuit, pente, départ mini et maxi du circuit B.

L'add-on change la valeur au moment où la chaudière relit ses registres, puis attend qu'elle la renvoie. Après 5 essais sans effet, il abandonne. Le résultat est dans l'entité « Dernière Ecriture » et dans le journal. Les modes, l'horloge et les horaires ne sont jamais modifiés.

## Changements par rapport au code d'origine

- mode Delta réécrit, avec les deux allures et leurs compteurs ;
- entités visibles dès la connexion au broker, sans redémarrer Home Assistant, et nommées `chaudiere_…` ;
- `time_sync: false` désactive vraiment la mise à l'heure ;
- température calculée et température de départ du circuit B ajoutées ;
- une date invalide ou une coupure de la passerelle n'arrête plus la lecture : l'add-on se relance après 30 s.

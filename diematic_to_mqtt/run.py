"""Lanceur de l'add-on : prépare la configuration, vérifie la passerelle, lance le script et le relance s'il s'arrête."""
import configparser
import json
import os
import signal
import socket
import subprocess
import sys
import time
import urllib.request

RETRY_DELAY = 30
APP_DIR = "/app"


def log(message):
    print(time.strftime("%Y-%m-%d %H:%M:%S"), "- add-on -", message, flush=True)


def mqtt_settings(o):
    """Réglages saisis à la main s'il y en a, sinon ceux que Home Assistant fournit pour Mosquitto."""
    if o.get("mqtt_host"):
        return {
            "host": o["mqtt_host"],
            "port": o.get("mqtt_port") or 1883,
            "username": o.get("mqtt_user") or "",
            "password": o.get("mqtt_password") or "",
        }
    request = urllib.request.Request(
        "http://supervisor/services/mqtt",
        headers={"Authorization": "Bearer " + os.environ.get("SUPERVISOR_TOKEN", "")},
    )
    with urllib.request.urlopen(request, timeout=10) as answer:
        return json.load(answer)["data"]


def write_configuration(o, mqtt):
    # Sans interpolation : un « % » dans le mot de passe reste valable (voir Diematic32MQTT.py)
    conf = configparser.ConfigParser(interpolation=None)
    conf.optionxform = str
    conf["Modbus"] = {
        "ip": o["modbus_ip"].strip(),
        "port": o["modbus_port"],
        "regulatorAddress": "0x0A",
        "interfaceAddress": "0x32",
    }
    conf["MQTT"] = {
        "brokerHost": mqtt["host"],
        "brokerPort": mqtt["port"],
        "brokerLogin": mqtt.get("username") or "",
        "brokerPassword": mqtt.get("password") or "",
        "topicPrefix": o["mqtt_topic_prefix"],
        "clientId": o["mqtt_client_id"],
    }
    conf["Boiler"] = {
        "regulatorType": o["regulateur"],
        "timezone": o["timezone"],
        "timeSync": o["time_sync"],
        "writeEnabled": o.get("autoriser_ecriture", False),
        "period": o["period"],
        "enable_circuit_A": o["enable_circuit_a"],
        "enable_circuit_B": o["enable_circuit_b"],
        "enable_circuit_C": o["enable_circuit_c"],
    }
    conf["Home Assistant"] = {
        "MQTT_DiscoveryEnable": True,
        "discovery_prefix": "homeassistant",
    }
    os.makedirs(APP_DIR + "/conf", exist_ok=True)
    with open(APP_DIR + "/conf/Diematic32MQTT.conf", "w", encoding="utf-8") as f:
        conf.write(f)
    with open(APP_DIR + "/conf/logging.conf", "w", encoding="utf-8") as f:
        f.write(f"""[loggers]
keys=root

[logger_root]
level={o['log_level']}
handlers=console

[formatters]
keys=simple

[formatter_simple]
format=%(asctime)s - %(name)s - %(levelname)s - %(message)s

[handlers]
keys=console

[handler_console]
class=StreamHandler
formatter=simple
args=(sys.stdout,)
""")


def gateway_problem(ip, port):
    try:
        socket.create_connection((ip, port), timeout=5).close()
    except ConnectionRefusedError:
        return "la passerelle répond mais refuse le port : vérifier Work Mode = TCP Server et le numéro de port"
    except OSError as exc:
        return f"passerelle injoignable ({exc}) : vérifier l'IP, le câble réseau et la règle du pare-feu"
    return None


child = None


def stop(signum, frame):
    if child and child.poll() is None:
        child.send_signal(signal.SIGTERM)
        child.wait()
    sys.exit(0)


def main():
    global child
    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)

    with open("/data/options.json", encoding="utf-8") as f:
        o = json.load(f)

    if not o["modbus_ip"].strip():
        log("modbus_ip est vide : saisir l'IP de la passerelle dans Configuration, puis redémarrer l'add-on")
        while True:
            time.sleep(3600)

    while True:
        ip, port = o["modbus_ip"].strip(), int(o["modbus_port"])
        problem = gateway_problem(ip, port)
        if problem:
            log(f"{ip}:{port} : {problem}")
        else:
            log(f"{ip}:{port} : passerelle joignable")
            try:
                write_configuration(o, mqtt_settings(o))
            except (OSError, KeyError, ValueError) as exc:
                log(f"broker MQTT introuvable ({exc}) : vérifier que Mosquitto est démarré")
            else:
                # Certaines passerelles n'acceptent qu'une connexion : laisser celle du test se fermer
                time.sleep(2)
                child = subprocess.Popen([sys.executable, "-u", "Diematic32MQTT.py"], cwd=APP_DIR)
                child.wait()
                log("le script s'est arrêté")
        log(f"nouvel essai dans {RETRY_DELAY} s")
        time.sleep(RETRY_DELAY)


main()

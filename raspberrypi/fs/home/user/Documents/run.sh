#!/bin/bash
source /home/${USER}/Documents/venv/bin/activate
sudo pigpiod
GPIOZERO_PIN_FACTORY=pigpio python3 /home/${USER}/Documents/main.py --gui --model /home/${USER}/Documents/models/yolov6_facev35.tflite

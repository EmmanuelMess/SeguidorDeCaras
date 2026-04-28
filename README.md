# Seguidor de caras

Un seguidor de caras muy simple, usando una Raspberry Pi Zero.

## Demostración

![](maker-face-follower.gif)

## Partes

* Partes impresas (`soporte 1.STL`, `soporte 2.STL`, `soporte 3.STL` en la carpeta `impresion`)
* 1 Raspberry Pi Zero (RPi Zero)
* Cámara USB (dependiendo la conexión mécanica, se pueden tener que modificar las partes impresas)
* Monitor (entrada HDMI)
* Hub USB3.0 de calidad con 4 puertos minimo
* 2 motores SG90
* Tarjeta microSD
* Mouse y teclado USB
* Cable miniHDMI a HDMI (comúnmente vendido como un cable HDMI macho a HDMI macho y un adaptador miniHDMI macho a HDMI hembra)
* Cable USB-A macho a USB-A macho
* Cable micro USB macho a USB-A hembra, llamado comúnmente "USB OTG cable" 
* Cargador de celular de (al menos) 2A con salida USB-A
* Pendrive USB

## Instrucciones

1. Flashear la tarjeta microSD usando el [Raspberry Pi Imager](https://www.raspberrypi.com/documentation/computers/getting-started.html#imager-install) con Raspberry OS **legacy** (ver https://github.com/raspberrypi/linux/issues/5737)
1. Conectar el cable "USB OTG" a la placa (los dos USB de la placa no son iguales, usar el que es USB y no PWR), conectar cable micro USB macho a USB-A hembra al HUB USB 3.0, conectar al HUB USB 3.0 teclado, mouse y cargador de celular (usar el cable USB-A a USB-A si es necesario)
1. Para que la placa funcione correctamente cambiar la línea `dtoverlay=dwc2,dr_mode=peripheral` por `dtoverlay=dwc2,dr_mode=host` (si no existe, agregarla en debajo de \[all\]) en el archivo `config.txt` en la microSD. Luego agregar `modules-load=dwc2,g_ether` luego de `rootwait` en cmdline.txt. Los archivos `cmdline.txt` y `config.txt` de referencia están disponibles en la carpeta `raspberrypi/microSD`
1. Conectar el monitor usando el cable miniHDMI a HDMI
1. Pasar los archivos en "raspberry pi/fs/home/user" a la carpeta de usuario en la RPi Zero usando el pendrive USB
1. Apagar el salvapantallas:
```commandline
xset s 0
xset -dpms
```
1. Conectar un celular o computadora que pueda compartir internet por USB al hub, y conectar el internet, verificar la conexion desde la placa
1. Instalar dependencias:
```commandline
cd ~/Documents/
sudo apt install python3-numpy libatlas-base-dev python3-opencv python3-pil.imagetk
python3 -m venv --system-site-packages venv
source venv/bin/activate
python3 -m pip install -r requirements.txt
python3 -m pip install https://github.com/driedler/tflite_micro_runtime/releases/download/1.2.2/tflite_micro_runtime-1.2.2-cp39-cp39-linux_armv6l.whl
```
1. Validar funcionamiento:
```commandline
cd ~/Documents/
source venv/bin/activate
python3 ./main.py --image grace_hopper.jpg
```
1. En este momento ya no se necesita internet


### Armar

1. Imprimir las partes en la carpeta `impresion`: `soporte 1.STL`, `soporte 2.STL`, `soporte 3.STL`

Imagenes del armado:

<img src="assembly-1.jpeg" width="200px"/> <img src="assembly-2.jpeg" width="200px"/> <img src="assembly-3.jpeg" width="200px"/> 

1. Verificar la conexión mecánica de la cámara 
1. Conectar tierra y 5V de los motores a pines de tierra y 5V en la RPi Zero https://pinout.xyz/ 
1. Conectar el control del motor del ángulo horizontal al pin 12 de la RPi Zero, ver https://pinout.xyz/pinout/pin12_gpio18/
1. Conectar el control del motor del ángulo vertical al pin 13 de la RPi Zero, ver https://pinout.xyz/pinout/pin13_gpio27/
1. Calibrar los motores
1. Reiniciar la placa

## La red neuronal

La red para este proyecto es [YOLOv6 optimized for microsecond face detection](https://www.kaggle.com/code/emmanuelmess/yolov6-optimized-for-microsecond-face-detection). El archivo de salida relevante es `best_integer_quant.tflite.

Tener en cuenta que la inferencia tiene que estar en el orden de ~100μs en la GPU P100 de Kaggle para que el bucle de trabajo en la RPi Zero sea de 1s.

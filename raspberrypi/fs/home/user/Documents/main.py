import argparse
import time

from gpiozero import Servo
from tkinter import Tk, Label
import numpy as np
from PIL import Image, ImageDraw, ImageTk
import cv2 as cv
import tflite_micro_runtime.interpreter as tflite

from V4L2Capture import V4L2Capture

threshold = 0.3

camera_height = 480
camera_width = 640


def infer(image, interpreter):
    # preprocess:
    start_preprocess = time.time()
    input_details = interpreter.get_input_details()

    # Obtain the height and width of the corresponding image from the input tensor
    input_height = input_details[0]['shape'][1]
    input_width = input_details[0]['shape'][2]

    # Resize the image to the corresponding size of the input tensor and store it in a new variable
    image_resized = image.resize((input_width, input_height), Image.NEAREST)

    input_data = np.array(image_resized)
    input_data = np.true_divide(input_data, 255, dtype=np.float32)
    input_data = input_data[np.newaxis, :]

    # inference
    interpreter.set_tensor(input_details[0]['index'], input_data)
    end_preprocess = time.time()
    print(f"\tpreprocess time: {end_preprocess - start_preprocess:.3f}s")

    # infer
    start_infer = time.time()
    interpreter.invoke()
    end_infer = time.time()
    print(f"\tinfer time: {end_infer - start_infer:.3f}s")

    # postprocess:
    start_postprocess = time.time()
    output_details = interpreter.get_output_details()

    # Obtaining output results
    output = interpreter.get_tensor(output_details[0]['index'])
    output = output[0]
    output = output.T
    end_postprocess = time.time()
    print(f"\tpostprocess time: {end_postprocess - start_postprocess:.3f}s")

    return output


def drawOutputs(output, image):
    start_draw = time.time()

    # Get coordinates of bounding box, first 4 columns of output tensor
    boxes_xywh = output[..., :4]
    # Get score value, 4th column of output tensor
    scores = output[..., 4]
    n = 1
    first_n_idx = np.argpartition(scores, -n)[-n:]

    # Bounding boxes, scores, and classes are drawn on the image
    draw = ImageDraw.Draw(image)

    for i, (box, score) in enumerate(zip(boxes_xywh[first_n_idx], scores[first_n_idx])):
        if score < threshold:
            continue

        x_center, y_center, width, height = box

        x1 = int((x_center - width / 2) * image.width)
        y1 = int((y_center - height / 2) * image.height)
        x2 = int((x_center + width / 2) * image.width)
        y2 = int((y_center + height / 2) * image.height)

        first = i == 0
        color = "blue" if first else "red"

        draw.rectangle([x1, y1, x2, y2], outline=color, width=2)

    end_draw = time.time()

    print(f"\tdraw time: {end_draw - start_draw:0.3f}s")


def moveServos(output, servo_yaw, servo_pitch):
    start_move = time.time()

    # Get coordinates of bounding box, first 4 columns of output tensor
    boxes_xywh = output[..., :4]
    # Get score value, 4th column of output tensor
    scores = output[..., 4]
    first_idx = np.argmax(scores)

    if scores[first_idx] < threshold:
        return

    x_center, y_center, _, _ = boxes_xywh[first_idx]

    # This converts uv camera coordinates to robot coordinates to rotation in robot coordinates
    yaw = -((x_center - 0.5) * 2)
    pitch = (y_center - 0.5) * 2

    servo_yaw.value = yaw
    servo_pitch.value = pitch

    print(f"\t\tyaw = {yaw} | pitch = {pitch}")

    end_move = time.time()

    print(f"\tmove time: {end_move - start_move:0.3f}s")
    pass


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        '--gui',
        default=False,
        action='store_true')
    parser.add_argument(
        '-i',
        '--image',
        default=None,
        help='image to be classified')
    parser.add_argument(
        '-m',
        '--model_file',
        default="./models/model.tflite",
        help='.tflite model to be executed')
    parser.add_argument(
        '--save_detections',
        default=False,
        action='store_true')
    args = parser.parse_args()

    # Either from file or from camera
    from_file = args.image is not None

    interpreter = tflite.Interpreter(model_path=args.model_file, tensor_arena_size=16 * 1024 * 1024)
    interpreter.allocate_tensors()

    servo_yaw = Servo(12)
    servo_pitch = Servo(13)
    capture = None
    root = None
    raw_numpy_frame = None

    while True:
        print("==start loop==")
        start_loop = time.time()

        if from_file:
            start_read = time.time()
            image = Image.open(f'./{args.image}').convert('RGB')
            end_read = time.time()
            print(f"\tread time: {end_read - start_read:0.3f}s")
        else:
            while capture is None:
                capture = V4L2Capture(0, camera_width, camera_height, False)

                if not capture.isOpened():
                    capture = None
                    time.sleep(2)

            start_capture = time.time()
            if raw_numpy_frame is None:
                raw_numpy_frame = np.empty((camera_height, camera_width, 3), dtype=np.uint8)

            raw_numpy_frame = capture.read(raw_numpy_frame)

            if raw_numpy_frame is None:
                # Reopen the camera
                capture = None
                continue

            raw_numpy_frame = cv.cvtColor(raw_numpy_frame, cv.COLOR_BGR2RGB)
            image = Image.fromarray(raw_numpy_frame, mode="RGB")

            end_capture = time.time()
            print(f"\tcapture time: {end_capture - start_capture:0.3f}s")

        image = image.resize((camera_width, camera_height), resample=Image.NEAREST)

        output = infer(image, interpreter)

        drawOutputs(output, image)
        moveServos(output, servo_yaw, servo_pitch)

        if args.gui:
            if root is None:
                root = Tk()
                tkImage = ImageTk.PhotoImage(image)
                label = Label(root, image=tkImage)
                label.image = tkImage
                label.pack()
                root.update()

            start_ui_update = time.time()
            tkImage = ImageTk.PhotoImage(image)
            label.configure(image=tkImage)
            label.image = ImageTk.PhotoImage(image)
            root.update()
            end_ui_update = time.time()

            print(f"\tui time: {end_ui_update - start_ui_update:0.3f}s")

        if args.save_detections:
            # Saving Images
            start_save = time.time()
            image.save(f"./detected_{args.image}")
            end_save = time.time()
            print(f"\tsave time: {end_save - start_save:0.3f}s")

        end_loop = time.time()

        print(f"loop time {end_loop - start_loop:0.3f}s")


if __name__ == '__main__':
    main()


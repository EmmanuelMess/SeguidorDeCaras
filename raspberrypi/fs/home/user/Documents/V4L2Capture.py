import v4l2
import fcntl
import mmap
import select
import time
import numpy as np
import cv2 as cv

class V4L2Capture:
    def __init__(self, id: int, width: int, height: int, lossless: bool=False):
        try:
            self.file = open(f'/dev/video{id}', 'rb+', buffering=0)
            self.opened = True
        except FileNotFoundError:
            self.opened = False
            return
        # get device capabilities
        capability = v4l2.v4l2_capability()
        fcntl.ioctl(self.file, v4l2.VIDIOC_QUERYCAP, capability)

        # device setup
        format = v4l2.v4l2_format()
        format.type = v4l2.V4L2_BUF_TYPE_VIDEO_CAPTURE
        fcntl.ioctl(self.file, v4l2.VIDIOC_G_FMT, format)  # get current settings

        format.fmt.pix.pixelformat = v4l2.V4L2_PIX_FMT_YUYV if lossless else v4l2.V4L2_PIX_FMT_MJPEG
        format.fmt.pix.width = width
        format.fmt.pix.height = height
        fcntl.ioctl(self.file, v4l2.VIDIOC_S_FMT, format)  # save new settings

        fcntl.ioctl(self.file, v4l2.VIDIOC_G_FMT, format)  # get new settings
        self.width = format.fmt.pix.width
        self.height = format.fmt.pix.height
        self.format = format.fmt.pix.pixelformat

        # streamparam
        # somewhere in here you can set the camera framerate
        parm = v4l2.v4l2_streamparm()
        parm.type = v4l2.V4L2_BUF_TYPE_VIDEO_CAPTURE
        parm.parm.capture.capability = v4l2.V4L2_CAP_TIMEPERFRAME
        fcntl.ioctl(self.file, v4l2.VIDIOC_G_PARM, parm)
        fcntl.ioctl(self.file, v4l2.VIDIOC_S_PARM, parm)  # just got with the defaults

        # init mmap capture
        req = v4l2.v4l2_requestbuffers()
        req.type = v4l2.V4L2_BUF_TYPE_VIDEO_CAPTURE
        req.memory = v4l2.V4L2_MEMORY_MMAP
        req.count = 1 # A single buffer, we don't use it normally, because the Pi Zero only has a single core
        fcntl.ioctl(self.file, v4l2.VIDIOC_REQBUFS, req)  # tell the driver that we want some buffers

        self.buffers = []

        # VIDIOC_QUERYBUF, mmap, VIDIOC_QBUF
        for i in range(req.count):
            # setup a buffer
            buffer = v4l2.v4l2_buffer()
            buffer.type = v4l2.V4L2_BUF_TYPE_VIDEO_CAPTURE
            buffer.memory = v4l2.V4L2_MEMORY_MMAP
            buffer.index = i
            fcntl.ioctl(self.file, v4l2.VIDIOC_QUERYBUF, buffer)

            memory = mmap.mmap(self.file.fileno(), buffer.length, mmap.MAP_SHARED, mmap.PROT_READ | mmap.PROT_WRITE,
                           offset=buffer.m.offset)
            self.buffers.append(memory)

            # queue the buffer for capture
            fcntl.ioctl(self.file, v4l2.VIDIOC_QBUF, buffer)

        # Start streaming
        self.buffer_type = v4l2.v4l2_buf_type(v4l2.V4L2_BUF_TYPE_VIDEO_CAPTURE)
        fcntl.ioctl(self.file, v4l2.VIDIOC_STREAMON, self.buffer_type)

        t0 = time.time()
        max_t = 1
        ready_to_read, ready_to_write, in_error = ([], [], [])
        while len(ready_to_read) == 0 and time.time() - t0 < max_t:
            ready_to_read, ready_to_write, in_error = select.select([self.file], [], [], max_t)

        # Remove the buffer from the queue, to prevent the driver wasting time writing frames
        self.buffer = v4l2.v4l2_buffer()
        self.buffer.type = v4l2.V4L2_BUF_TYPE_VIDEO_CAPTURE
        self.buffer.memory = v4l2.V4L2_MEMORY_MMAP
        fcntl.ioctl(self.file, v4l2.VIDIOC_DQBUF, self.buffer)  # get image from the driver queue

    def isOpened(self) -> bool:
        return self.opened

    def read(self, frame: np.ndarray = None):
        fcntl.ioctl(self.file, v4l2.VIDIOC_QBUF, self.buffer)  # requeue the buffer

        # Get the buffer back with a frame
        self.buffer = v4l2.v4l2_buffer()
        self.buffer.type = v4l2.V4L2_BUF_TYPE_VIDEO_CAPTURE
        self.buffer.memory = v4l2.V4L2_MEMORY_MMAP
        fcntl.ioctl(self.file, v4l2.VIDIOC_DQBUF, self.buffer)  # get image from the driver queue
        memory = self.buffers[self.buffer.index]
        data = memory.read(self.buffer.bytesused)

        if self.format == v4l2.V4L2_PIX_FMT_YUYV:
            yuyvFrame = np.frombuffer(data, dtype=np.uint8).reshape((self.height, self.width, 2))
            frame = cv.cvtColor(yuyvFrame, cv.COLOR_YUV2BGR_YUYV, frame)
        elif self.format == v4l2.V4L2_PIX_FMT_MJPEG:
            mjpegFrame = np.frombuffer(data, dtype=np.uint8)
            frame = cv.imdecode(mjpegFrame, cv.IMREAD_COLOR)
        else:
            print(f"Invalid format: {self.format}")
            return None

        memory.seek(0)

        return frame


    def close(self):
        # Stop streaming
        fcntl.ioctl(self.file, v4l2.VIDIOC_STREAMOFF, self.buffer_type)

        self.file.close()
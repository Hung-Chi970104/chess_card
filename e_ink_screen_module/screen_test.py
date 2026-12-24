"""Chess card screen test (MicroPython, RP2040).

Copy this file and epaper2in7.py to the board, then run this one.
It draws black, white and a checkerboard, then sleeps and wakes the screen 10 times.
It prints PASS, or the step where the screen stopped answering.

What it changes in epaper2in7.py, and where each change comes from:
- SPI at 10 MHz, not 20: EK79652AC datasheet 10.4, write clock cycle 100 ns minimum.
- 0x50 = 0x57 (border and data interval): Waveshare epd2in7.py, init().
- 0x50 = 0xF7, then power off (0x02), before deep sleep: Waveshare epd2in7.py, sleep().
- BUSY is checked both ways, so a bad connection prints FAIL: it neither hangs nor passes.
"""

from machine import Pin, SPI
import framebuf
import time
import epaper2in7

POWER_OFF = 0x02
BORDER_AND_INTERVAL = 0x50
BUSY_LIMIT_MS = 15000
FASTEST_REFRESH_MS = 500  # a real refresh takes seconds; quicker means BUSY never moved
CYCLES = 10


class Screen(epaper2in7.EPD):
    step = "start"

    def init(self):
        super().init()
        self._command(BORDER_AND_INTERVAL, b"\x57")

    def wait_until_idle(self):
        start = time.ticks_ms()
        while self.busy.value() == 0:
            if time.ticks_diff(time.ticks_ms(), start) > BUSY_LIMIT_MS:
                raise RuntimeError("BUSY stayed low during: " + self.step)
            time.sleep_ms(20)

    def sleep(self):
        self._command(BORDER_AND_INTERVAL, b"\xF7")
        self._command(POWER_OFF)
        time.sleep_ms(5)
        self.wait_until_idle()
        super().sleep()


def checkerboard(fb, invert=0):
    fb.fill(1)
    for row in range(12):
        for col in range(8):
            if (row + col + invert) % 2:
                fb.fill_rect(col * 22, row * 22, 22, 22, 0)


def main():
    spi = SPI(0, baudrate=10_000_000, polarity=0, phase=0, sck=Pin(18), mosi=Pin(19))
    screen = Screen(spi, Pin(17), Pin(20), Pin(21), Pin(22))
    print("SPI:", spi)
    buf = bytearray(screen.width * screen.height // 8)
    fb = framebuf.FrameBuffer(buf, screen.width, screen.height, framebuf.MONO_HLSB)

    def show(name):
        screen.step = name
        start = time.ticks_ms()
        screen.display_frame(buf)
        took = time.ticks_diff(time.ticks_ms(), start)
        print(name, took, "ms")
        if took < FASTEST_REFRESH_MS:
            raise RuntimeError("the screen never went busy during: " + name)

    try:
        screen.step = "first init"
        screen.init()
        fb.fill(0)
        show("black")
        fb.fill(1)
        show("white")
        checkerboard(fb)
        show("checkerboard")
        for n in range(1, CYCLES + 1):
            screen.step = "sleep %d" % n
            screen.sleep()
            time.sleep_ms(1000)
            screen.step = "wake %d" % n
            screen.init()
            checkerboard(fb, n % 2)
            show("redraw %d" % n)
        fb.fill(1)
        show("clear")
        screen.step = "last sleep"
        screen.sleep()
        print("PASS: every step answered. Now check by eye: no ghosting, no grey patches.")
    except RuntimeError as error:
        print("FAIL:", error)


main()

import unittest
from threading import Event
from unittest.mock import MagicMock, patch

from nxt.sensor import Mode, Type, generic
from nxt.sensor.digital import SensorInfo

from nxt_python import (
    ColorSensor,
    LightSensor,
    NxtBrick,
    Port,
    SoundSensor,
    TemperatureSensor,
    TouchSensor,
    UltrasonicSensor,
)
from nxt_python.viewer import read_sensor


class SensorTests(unittest.TestCase):
    def test_sensors_use_upstream_drivers_and_read_in_background(self) -> None:
        cases = [
            (TouchSensor, generic.Touch, True),
            (LightSensor, generic.Light, 3),
            (SoundSensor, generic.Sound, 3),
            (UltrasonicSensor, generic.Ultrasonic, 32),
            (ColorSensor, generic.Color, generic.Color.DetectedColor.GREEN),
            (TemperatureSensor, generic.Temperature, 0.1),
        ]
        for sensor_class, driver, expected in cases:
            with self.subTest(sensor=sensor_class.__name__):
                transport = MagicMock()
                transport.get_input_values.side_effect = lambda port: (
                    port, True, False, Type.SWITCH, Mode.RAW, 3, 3, 3, 3
                )
                transport.ls_get_status.return_value = 2
                transport.ls_read.return_value = b"\x00\x20"
                brick = NxtBrick(transport)
                sensor = sensor_class(brick, Port.S1, poll_interval=60)
                sampled = Event()
                original_sample = driver.get_sample

                def get_sample(reader):
                    result = original_sample(reader)
                    sampled.set()
                    return result

                try:
                    with (
                        patch.object(driver, "get_sample", get_sample),
                        patch.object(
                            generic.Ultrasonic,
                            "get_sensor_info",
                            return_value=SensorInfo(None, "LEGO", "Sonar"),
                        ),
                        patch("nxt.sensor.digital.time.sleep"),
                    ):
                        self.assertFalse(sensor.is_running)
                        sensor.run()
                        self.assertTrue(sampled.wait(2))
                        sensor.stop()
                    self.assertEqual(sensor.value, expected)
                    self.assertFalse(sensor.is_running)
                    self.assertEqual(brick.sensors, (sensor,))
                    transport.set_input_mode.assert_called()
                finally:
                    brick.close()

    def test_multiple_sensors_stop_before_transport_closes(self) -> None:
        transport = MagicMock()
        brick = NxtBrick(transport)
        touch = TouchSensor(brick, Port.S1, poll_interval=60)
        light = LightSensor(brick, Port.S2, poll_interval=60)
        touch_sampled = Event()
        light_sampled = Event()
        touch_reader = MagicMock()
        light_reader = MagicMock()
        touch_reader.get_sample.side_effect = lambda: touch_sampled.set() or True
        light_reader.get_sample.side_effect = lambda: light_sampled.set() or 123
        transport.__exit__.side_effect = lambda *_: (
            self.assertFalse(touch.is_running),
            self.assertFalse(light.is_running),
        )

        try:
            with (
                patch.object(TouchSensor, "_driver", return_value=touch_reader),
                patch.object(LightSensor, "_driver", return_value=light_reader),
            ):
                touch.run()
                light.run()
                self.assertTrue(touch_sampled.wait(2))
                self.assertTrue(light_sampled.wait(2))
                with self.assertRaisesRegex(RuntimeError, "already running"):
                    touch.run()
        finally:
            brick.close()
        self.assertEqual(touch.value, True)
        self.assertEqual(light.value, 123)
        transport.__exit__.assert_called_once_with(None, None, None)
        with self.assertRaisesRegex(RuntimeError, "closed"):
            touch.run()

    def test_invalid_or_duplicate_ports_and_invalid_interval(self) -> None:
        brick = NxtBrick(MagicMock())
        with self.assertRaisesRegex(ValueError, "port"):
            TouchSensor(brick, 1)
        for interval in (0, -1, float("inf"), float("nan")):
            with self.subTest(interval=interval):
                with self.assertRaisesRegex(ValueError, "poll_interval"):
                    TouchSensor(brick, Port.S1, interval)
        TouchSensor(brick, Port.S1)
        with self.assertRaisesRegex(ValueError, "already in use"):
            LightSensor(brick, Port.S1)
        brick.close()
        with self.assertRaisesRegex(RuntimeError, "closed"):
            TouchSensor(brick, Port.S2)

    def test_stopped_sensor_can_be_restarted(self) -> None:
        brick = NxtBrick(MagicMock())
        sensor = TouchSensor(brick, Port.S1, poll_interval=60)
        sampled = Event()
        reader = MagicMock()
        reader.get_sample.side_effect = lambda: sampled.set() or True
        try:
            with patch.object(TouchSensor, "_driver", return_value=reader) as driver:
                for _ in range(2):
                    sampled.clear()
                    sensor.run()
                    self.assertTrue(sampled.wait(2))
                    sensor.stop()
                self.assertEqual(driver.call_count, 2)
            self.assertTrue(sensor.value)
        finally:
            brick.close()

    def test_viewer_reads_and_reports_poll_errors(self) -> None:
        brick = NxtBrick(MagicMock())
        sensor = TouchSensor(brick, Port.S1)
        reader = MagicMock()
        reader.get_sample.side_effect = OSError("sensor read failed")
        try:
            with patch.object(TouchSensor, "_driver", return_value=reader):
                sensor.run()
                self.assertIsNotNone(sensor._thread)
                sensor._thread.join(timeout=2)
                with self.assertRaisesRegex(OSError, "sensor read failed"):
                    read_sensor(sensor)
            self.assertEqual(read_sensor(sensor).reading, "Stopped")
        finally:
            brick.close()

    def test_close_stops_other_sensors_when_one_poll_fails(self) -> None:
        transport = MagicMock()
        brick = NxtBrick(transport)
        touch = TouchSensor(brick, Port.S1)
        light = LightSensor(brick, Port.S2, poll_interval=60)
        failed = Event()
        sampled = Event()
        touch_reader = MagicMock()
        light_reader = MagicMock()

        def fail() -> None:
            failed.set()
            raise OSError("touch failed")

        touch_reader.get_sample.side_effect = fail
        light_reader.get_sample.side_effect = lambda: sampled.set() or 5
        with (
            patch.object(TouchSensor, "_driver", return_value=touch_reader),
            patch.object(LightSensor, "_driver", return_value=light_reader),
        ):
            try:
                touch.run()
                light.run()
                self.assertTrue(failed.wait(2))
                self.assertTrue(sampled.wait(2))
            finally:
                with self.assertRaisesRegex(OSError, "touch failed"):
                    brick.close()
        self.assertFalse(light.is_running)
        transport.__exit__.assert_called_once_with(None, None, None)

    def test_viewer_formats_readings_and_pending_sensor(self) -> None:
        brick = NxtBrick(MagicMock())
        sensor = TemperatureSensor(brick, Port.S4, poll_interval=60)
        reader = MagicMock()
        sampled = Event()
        reader.get_sample.side_effect = lambda: sampled.set() or 22.5
        try:
            self.assertEqual(read_sensor(sensor).reading, "Stopped")
            with patch.object(TemperatureSensor, "_driver", return_value=reader):
                sensor.run()
                self.assertTrue(sampled.wait(2))
                sensor.stop()
            snapshot = read_sensor(sensor)
            self.assertEqual(snapshot.port, Port.S4)
            self.assertEqual(snapshot.label, "S4 TemperatureSensor")
            self.assertEqual(snapshot.reading, "22.5 C (stopped)")
        finally:
            brick.close()


if __name__ == "__main__":
    unittest.main()

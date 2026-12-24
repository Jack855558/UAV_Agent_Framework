import time
import math
import re
import subprocess

from simulation.px4.process_manager import PX4ProcessManager


class PX4RuntimeVerifier:

    def __init__(
        self,
        process_manager=None,
        command_timeout=10
    ):

        if command_timeout <= 0:

            raise ValueError(
                "Command timeout must be positive."
            )

        self.process_manager = (
            process_manager
            if process_manager is not None
            else PX4ProcessManager()
        )

        self.command_timeout = command_timeout

        self.build_directory = (
            self.process_manager.build_directory
        )

        self.bin_directory = (
            self.build_directory / "bin"
        )


    def run_command(self, module, arguments=None):

        allowed_modules = {
            "listener",
            "uorb",
            "gz_bridge"
        }

        if module not in allowed_modules:

            raise ValueError(
                "Unsupported PX4 inspection module."
            )

        if arguments is None:

            arguments = []

        if (
            not isinstance(arguments, (list, tuple))
            or not all(
                isinstance(argument, str)
                for argument in arguments
            )
        ):

            raise ValueError(
                "Arguments must be a list or tuple of strings."
            )

        executable = (
            self.bin_directory / f"px4-{module}"
        )

        if not executable.is_file():

            raise FileNotFoundError(
                f"PX4 client not found: {executable}"
            )

        command = [
            str(executable)
        ]

        instance_id = getattr(
            self.process_manager,
            "instance_id",
            0
        )

        if instance_id != 0:

            command.extend([
                "--instance",
                str(instance_id)
            ])

        command.extend(arguments)

        result = subprocess.run(
            command,
            cwd=self.build_directory,
            env=self.process_manager.build_environment(),
            capture_output=True,
            text=True,
            timeout=self.command_timeout,
            check=True
        )

        return result.stdout


    def get_sensor_sample(self, sensor_name):

        if (
            not isinstance(sensor_name, str)
            or not re.fullmatch(
                r"[A-Za-z0-9_]+",
                sensor_name
            )
        ):

            raise ValueError(
                "Invalid sensor topic name."
            )

        return self.run_command(
            "listener",
            [sensor_name, "1"]
        )


    def extract_timestamp(self, output):

        match = re.search(
            r"^[ \t]*timestamp:[ \t]*(\d+)\b",
            output,
            flags=re.MULTILINE
        )

        if match is None:

            return None

        return int(match.group(1))


    def verify_sensor_available(self, sensor_name):

        try:

            output = self.get_sensor_sample(
                sensor_name
            )
        except (subprocess.SubprocessError, OSError) as error:

            return {
                "success": False,
                "sensor": sensor_name,
                "data_available": None,
                "timestamp": None,
                "output": getattr(error, "stdout", None),
                "stderr": getattr(error, "stderr", None),
                "return_code": getattr(error, "returncode", None),
                "message": (
                    f"PX4 sensor query failed: {error}"
                )
            }


        timestamp = self.extract_timestamp(output)

        available = (
            timestamp is not None
            and timestamp > 0
        )

        return {
            "success": available,
            "sensor": sensor_name,
            "data_available": available,
            "timestamp": timestamp,
            "output": output,
            "message": (
                "Sensor data available."
                if available
                else "Valid sensor timestamp not found."
            )
        }


    def verify_sensor_freshness(
        self,
        sensor_name,
        sample_interval=1.0
    ):

        if (
            isinstance(sample_interval, bool)
            or not isinstance(sample_interval, (int, float))
            or not math.isfinite(sample_interval)
            or sample_interval <= 0
        ):

            raise ValueError(
                "Sample interval must be positive and finite."
            )

        result = {
            "success": False,
            "sensor": sensor_name,
            "first_timestamp": None,
            "second_timestamp": None,
            "timestamp_delta": None,
            "timestamp_increasing": None,
            "first_sample": None,
            "second_sample": None,
            "message": None
        }

        first_sample = self.verify_sensor_available(
            sensor_name
        )

        result["first_sample"] = first_sample
        result["first_timestamp"] = first_sample["timestamp"]

        if not first_sample["success"]:

            result["message"] = (
                "First sensor sample unavailable."
            )

            return result

        time.sleep(sample_interval)

        second_sample = self.verify_sensor_available(
            sensor_name
        )

        result["second_sample"] = second_sample
        result["second_timestamp"] = second_sample["timestamp"]

        if not second_sample["success"]:

            result["message"] = (
                "Second sensor sample unavailable."
            )

            return result

        timestamp_delta = (
            second_sample["timestamp"]
            - first_sample["timestamp"]
        )

        increasing = timestamp_delta > 0

        result["timestamp_delta"] = timestamp_delta
        result["timestamp_increasing"] = increasing
        result["success"] = increasing

        if increasing:

            result["message"] = (
                "Sensor updates verified."
            )

        elif timestamp_delta == 0:

            result["message"] = (
                "Sensor timestamp unchanged."
            )

        else:

            result["message"] = (
                "Sensor timestamp moved backwards."
            )

        return result


    def verify_required_sensors(
        self,
        required_sensors=None,
        sample_interval=1.0
    ):

        if required_sensors is None:

            required_sensors = [
                "sensor_combined",
                "sensor_accel",
                "sensor_gyro",
                "sensor_mag",
                "sensor_baro",
                "sensor_gnss"
            ]

        if (
            not isinstance(required_sensors, (list, tuple))
            or not required_sensors
        ):

            raise ValueError(
                "Required sensors must be a non-empty list or tuple."
            )

        for sensor in required_sensors:

            if (
                not isinstance(sensor, str)
                or not re.fullmatch(
                    r"[A-Za-z0-9_]+",
                    sensor
                )
            ):

                raise ValueError(
                    "Invalid sensor topic name."
                )

        required_sensors = list(
            dict.fromkeys(required_sensors)
        )

        results = {}
        failed_sensors = []

        for sensor in required_sensors:

            result = self.verify_sensor_freshness(
                sensor_name=sensor,
                sample_interval=sample_interval
            )

            results[sensor] = result

            if not result["success"]:

                failed_sensors.append(sensor)

        success = not failed_sensors

        return {
            "success": success,
            "required_sensors": required_sensors,
            "successful_count": (
                len(required_sensors)
                - len(failed_sensors)
            ),
            "failed_count": len(failed_sensors),
            "failed_sensors": failed_sensors,
            "results": results,
            "message": (
                "Required sensor updates verified."
                if success
                else "Required sensor verification failed."
            )
        }





import asyncio
import json
import time
import subprocess
from datetime import datetime, timezone
from pathlib import Path

from simulation.px4.connection import PX4Connection
from verification.flight_verifier import FlightVerifier


TARGET_ALTITUDE_M = 5.0
ALTITUDE_TOLERANCE_M = 0.5
POSITION_TOLERANCE_M = 0.5
HOVER_DURATION_SECONDS = 5.0


async def wait_for_verification(
    check,
    timeout=30.0,
    poll_interval=0.5,
    max_observation_errors=3
):

    if (
        type(max_observation_errors) is not int
        or max_observation_errors < 0
    ):

        raise ValueError(
            "max_observation_errors must be "
            "a non-negative integer."
        )

    deadline = time.monotonic() + timeout

    last_result = None

    observations = []

    observation_errors = []

    def build_result(
        success,
        timed_out,
        stop_reason
    ):

        return {
            "success": success,
            "timed_out": timed_out,
            "last_result": last_result,
            "observations": observations,
            "observation_errors": observation_errors,
            "observation_error_count": len(
                observation_errors
            ),
            "stop_reason": stop_reason
        }

    while True:

        remaining = deadline - time.monotonic()

        if remaining <= 0:

            return build_result(
                False,
                True,
                "verification_timeout"
            )

        try:

            last_result = await asyncio.wait_for(
                check(),
                timeout=remaining
            )

        except subprocess.TimeoutExpired as error:

            observation_errors.append({
                "timestamp": time.time(),
                "error_type": type(error).__name__,
                "error": str(error)
            })

            if len(
                observation_errors
            ) > max_observation_errors:

                return build_result(
                    False,
                    False,
                    "observation_error_budget_exhausted"
                )

            await asyncio.sleep(
                min(
                    poll_interval,
                    max(
                        0,
                        deadline - time.monotonic()
                    )
                )
            )

            continue

        except TimeoutError:

            return build_result(
                False,
                True,
                "verification_timeout"
            )

        observations.append({
            "timestamp": time.time(),
            "result": last_result
        })

        if last_result["success"]:

            return build_result(
                True,
                False,
                "verified"
            )

        await asyncio.sleep(
            min(
                poll_interval,
                max(
                    0,
                    deadline - time.monotonic()
                )
            )
        )

def save_results(results):

    directory = Path("experiments/results")

    directory.mkdir(
        parents=True,
        exist_ok=True
    )

    timestamp = datetime.now(
        timezone.utc
    ).strftime("%Y%m%d_%H%M%S_%f")

    path = directory / (
        f"single_uav_preflight_{timestamp}.json"
    )

    with path.open("w") as file:

        json.dump(
            results,
            file,
            indent=4,
            default=str
        )

    return path


async def main():

    connection = PX4Connection(instance_id=0)

    verifier = FlightVerifier()

    start_time = time.monotonic()

    results = {
        "experiment": "single_uav_preflight",
        "success": False,
        "configuration": {
            "target_altitude_m": TARGET_ALTITUDE_M,
            "altitude_tolerance_m": ALTITUDE_TOLERANCE_M,
            "position_tolerance_m": POSITION_TOLERANCE_M,
            "hover_duration_seconds": HOVER_DURATION_SECONDS
        },
        "stages": {},
        "error": None,
        "cleanup_success": False
    }

    try:

        results["stages"]["connection"] = (
            await connection.connect()
        )

        async def check_preflight():

            snapshot = await connection.get_snapshot()

            verification = verifier.verify_preflight(
                snapshot
            )

            return {
                **verification,
                "snapshot": snapshot
            }

        print("Verifying preflight conditions...")

        preflight = await wait_for_verification(
            check_preflight,
            timeout=60.0
        )

        results["stages"]["preflight"] = preflight

        print(
            json.dumps(
                preflight["last_result"],
                indent=4
            )
        )

        if not preflight["success"]:

            raise RuntimeError(
                "Preflight verification failed."
            )

        results["success"] = True

        print("\nPASS: Preflight verification")

    except Exception as error:

        results["error"] = repr(error)

        print("ERROR:", repr(error))

    finally:

        try:

            await connection.close()

            results["cleanup_success"] = (
                not connection.connected
                and connection.system is None
            )

        except Exception as error:

            results["cleanup_error"] = repr(error)

        results["success"] = (
            results["success"]
            and results["cleanup_success"]
        )

        results["execution_seconds"] = (
            time.monotonic() - start_time
        )

        path = save_results(results)

        print("\nCleanup:", results["cleanup_success"])
        print("Overall success:", results["success"])
        print("Results saved:", path)

    return results["success"]


if __name__ == "__main__":

    success = asyncio.run(main())

    raise SystemExit(0 if success else 1)

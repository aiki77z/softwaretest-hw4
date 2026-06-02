import csv
import math
from pathlib import Path

from controller import Robot


TIME_STEP = 16
MAX_SPEED = 6.28
CALIBRATION_STEPS = 45
OBSTACLE_DELTA = 120
LOG_INTERVAL_STEPS = 30
WAYPOINT_REACHED_DISTANCE = 0.16
GOAL_REACHED_DISTANCE = 0.08
WAYPOINTS = [
    (-0.25, -1.05),
    (0.72, -1.05),
    (1.28, -0.95),
    (1.28, 0.75),
    (1.05, 1.05),
]


def get_device(robot, name):
    device = robot.getDevice(name)
    if device is None:
        raise RuntimeError(f"Device not found: {name}")
    return device


def get_optional_device(robot, name):
    device = robot.getDevice(name)
    if device is None:
        print(f'INFO: optional device "{name}" was not found; related data will be NA.')
    return device


def set_wheel_speeds(motors, left_speed, right_speed):
    # wheel1/wheel3 are on one side, wheel2/wheel4 are on the other side.
    motors["wheel1"].setVelocity(left_speed)
    motors["wheel3"].setVelocity(left_speed)
    motors["wheel2"].setVelocity(right_speed)
    motors["wheel4"].setVelocity(right_speed)


def get_heading_degrees(compass):
    if compass is None:
        return None
    values = compass.getValues()
    if values[0] == 0 and values[1] == 0:
        return 0.0
    # Webots compass returns a vector pointing to north in robot coordinates.
    heading = math.atan2(values[0], values[1])
    return (heading * 180.0 / math.pi + 360.0) % 360.0


def normalize_angle_degrees(angle):
    return (angle + 180.0) % 360.0 - 180.0


def target_heading_degrees(position, waypoint):
    dx = waypoint[0] - position[0]
    dy = waypoint[1] - position[1]
    return (math.atan2(dy, dx) * 180.0 / math.pi + 360.0) % 360.0


def distance_to_waypoint(position, waypoint):
    return math.hypot(waypoint[0] - position[0], waypoint[1] - position[1])


def detects_obstacle(value, baseline):
    if baseline is None:
        return False
    if baseline >= 500:
        return value < baseline - OBSTACLE_DELTA
    return value > baseline + OBSTACLE_DELTA


def get_camera_detection(camera):
    if camera is None:
        return "NA", 0, 0

    image = camera.getImage()
    if image is None:
        return "none", 0, 0

    width = camera.getWidth()
    height = camera.getHeight()
    red_pixels = 0
    blue_pixels = 0

    for y in range(0, height, 4):
        for x in range(0, width, 4):
            red = camera.imageGetRed(image, width, x, y)
            green = camera.imageGetGreen(image, width, x, y)
            blue = camera.imageGetBlue(image, width, x, y)
            if red > 120 and red > green * 1.5 and red > blue * 1.5:
                red_pixels += 1
            elif blue > 120 and blue > red * 1.5 and blue > green * 1.5:
                blue_pixels += 1

    if red_pixels >= 8 and red_pixels > blue_pixels:
        return "red", red_pixels, blue_pixels
    if blue_pixels >= 8 and blue_pixels > red_pixels:
        return "blue", red_pixels, blue_pixels
    return "none", red_pixels, blue_pixels


def create_log_writer():
    project_root = Path(__file__).resolve().parents[2]
    log_dir = project_root / "test_data"
    log_dir.mkdir(exist_ok=True)
    log_file = (log_dir / "runtime_log.csv").open("w", newline="", encoding="utf-8")
    writer = csv.writer(log_file)
    writer.writerow(
        [
            "step",
            "time_s",
            "ds_left",
            "ds_right",
            "gps_x",
            "gps_y",
            "heading_deg",
            "waypoint_index",
            "target_x",
            "target_y",
            "camera_target",
            "camera_red_pixels",
            "camera_blue_pixels",
            "state",
        ]
    )
    return log_file, writer


def main():
    robot = Robot()

    motors = {
        "wheel1": get_device(robot, "wheel1"),
        "wheel2": get_device(robot, "wheel2"),
        "wheel3": get_device(robot, "wheel3"),
        "wheel4": get_device(robot, "wheel4"),
    }
    for motor in motors.values():
        motor.setPosition(float("inf"))
        motor.setVelocity(0.0)

    ds_left = get_device(robot, "ds_left")
    ds_right = get_device(robot, "ds_right")
    ds_left.enable(TIME_STEP)
    ds_right.enable(TIME_STEP)

    gps = get_optional_device(robot, "gps")
    compass = get_optional_device(robot, "compass")
    camera = get_optional_device(robot, "camera")
    if gps is not None:
        gps.enable(TIME_STEP)
    if compass is not None:
        compass.enable(TIME_STEP)
    if camera is not None:
        camera.enable(TIME_STEP)

    log_file, log_writer = create_log_writer()

    step_count = 0
    recovery_steps = 0
    turn_steps = 0
    left_samples = []
    right_samples = []
    left_baseline = None
    right_baseline = None
    waypoint_index = 0
    boundary_escape_phase = 0
    boundary_escape_steps = 0
    goal_reached = False

    while robot.step(TIME_STEP) != -1:
        left_value = ds_left.getValue()
        right_value = ds_right.getValue()
        position = gps.getValues() if gps is not None else None
        heading = get_heading_degrees(compass)
        camera_target, camera_red_pixels, camera_blue_pixels = get_camera_detection(camera)

        if step_count < CALIBRATION_STEPS:
            set_wheel_speeds(motors, 0.0, 0.0)
            left_samples.append(left_value)
            right_samples.append(right_value)
            state = "calibrating_sensors"
            obstacle_left = False
            obstacle_right = False
        else:
            if left_baseline is None or right_baseline is None:
                left_baseline = sum(left_samples) / len(left_samples)
                right_baseline = sum(right_samples) / len(right_samples)
                print(
                    "INFO: distance sensor baseline calibrated: "
                    f"left={left_baseline:.2f}, right={right_baseline:.2f}"
                )
            obstacle_left = detects_obstacle(left_value, left_baseline)
            obstacle_right = detects_obstacle(right_value, right_baseline)

            state = "forward"
            target = WAYPOINTS[min(waypoint_index, len(WAYPOINTS) - 1)]
            if position is not None:
                target_distance = distance_to_waypoint(position, target)
                if waypoint_index == len(WAYPOINTS) - 1 and target_distance < GOAL_REACHED_DISTANCE:
                    goal_reached = True
                elif target_distance < WAYPOINT_REACHED_DISTANCE:
                    waypoint_index = min(waypoint_index + 1, len(WAYPOINTS) - 1)
                    target = WAYPOINTS[waypoint_index]

                # Escape from upper/left wall loops before local avoidance takes over.
                near_upper_left = position[1] > 0.85 and position[0] < -0.75
                if near_upper_left and boundary_escape_steps == 0 and not goal_reached:
                    boundary_escape_phase = 1
                    boundary_escape_steps = 45

            if goal_reached:
                set_wheel_speeds(motors, 0.0, 0.0)
                state = "goal_reached"
            elif boundary_escape_steps > 0:
                if boundary_escape_phase == 1:
                    set_wheel_speeds(motors, -0.42 * MAX_SPEED, -0.42 * MAX_SPEED)
                    if boundary_escape_steps == 1:
                        boundary_escape_phase = 2
                        boundary_escape_steps = 55
                    else:
                        boundary_escape_steps -= 1
                else:
                    set_wheel_speeds(motors, 0.42 * MAX_SPEED, -0.42 * MAX_SPEED)
                    boundary_escape_steps -= 1
                    if boundary_escape_steps == 0:
                        boundary_escape_phase = 0
                state = "boundary_escape"
            elif recovery_steps > 0:
                set_wheel_speeds(motors, -0.35 * MAX_SPEED, -0.35 * MAX_SPEED)
                recovery_steps -= 1
                state = "backward_recovery"
            elif turn_steps > 0:
                set_wheel_speeds(motors, -0.3 * MAX_SPEED, 0.3 * MAX_SPEED)
                turn_steps -= 1
                state = "turn_recovery"
            elif obstacle_left and obstacle_right:
                recovery_steps = 18
                turn_steps = 28
                set_wheel_speeds(motors, -0.35 * MAX_SPEED, -0.35 * MAX_SPEED)
                state = "both_obstacles"
            elif obstacle_left:
                set_wheel_speeds(motors, 0.45 * MAX_SPEED, -0.15 * MAX_SPEED)
                state = "avoid_left"
            elif obstacle_right:
                set_wheel_speeds(motors, -0.15 * MAX_SPEED, 0.45 * MAX_SPEED)
                state = "avoid_right"
            elif position is not None and heading is not None:
                desired_heading = target_heading_degrees(position, target)
                heading_error = normalize_angle_degrees(desired_heading - heading)
                turn = max(min(heading_error / 80.0, 0.45), -0.45)
                if waypoint_index == len(WAYPOINTS) - 1:
                    forward = 0.20 if abs(heading_error) < 65 else 0.08
                else:
                    forward = 0.36 if abs(heading_error) < 65 else 0.12
                set_wheel_speeds(
                    motors,
                    (forward - turn) * MAX_SPEED,
                    (forward + turn) * MAX_SPEED,
                )
                state = f"goto_wp_{waypoint_index}"
            else:
                set_wheel_speeds(motors, 0.42 * MAX_SPEED, 0.42 * MAX_SPEED)
                state = "forward"

        current_target = WAYPOINTS[min(waypoint_index, len(WAYPOINTS) - 1)]
        x_text = f"{position[0]:.3f}" if position is not None else "NA"
        y_text = f"{position[1]:.3f}" if position is not None else "NA"
        heading_text = f"{heading:.1f}" if heading is not None else "NA"

        if step_count % 60 == 0:
            print(
                f"step={step_count}, ds_left={left_value:.2f}, "
                f"ds_right={right_value:.2f}, x={x_text}, "
                f"y={y_text}, heading={heading_text}, "
                f"wp={waypoint_index}, camera={camera_target}, state={state}"
            )
        if step_count % LOG_INTERVAL_STEPS == 0:
            log_writer.writerow(
                [
                    step_count,
                    f"{robot.getTime():.3f}",
                    f"{left_value:.2f}",
                    f"{right_value:.2f}",
                    f"{position[0]:.4f}" if position is not None else "NA",
                    f"{position[1]:.4f}" if position is not None else "NA",
                    f"{heading:.2f}" if heading is not None else "NA",
                    waypoint_index,
                    f"{current_target[0]:.2f}",
                    f"{current_target[1]:.2f}",
                    camera_target,
                    camera_red_pixels,
                    camera_blue_pixels,
                    state,
                ]
            )
            log_file.flush()
        step_count += 1


if __name__ == "__main__":
    main()

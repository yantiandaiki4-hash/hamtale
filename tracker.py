"""Analyze hamster.mp4 and save Food / Water / Wheel activity to activity_log.csv.

Run from this folder:
    python tracker.py
Press q to stop early. Results are saved either way.
"""

from pathlib import Path

import cv2
import pandas as pd

BASE_DIR = Path(__file__).resolve().parent
# The small hamster.mp4 is for the website. Measure the full recording when it is here.
VIDEO_PATH = BASE_DIR / "hamster_original.mp4"
if not VIDEO_PATH.is_file():
    VIDEO_PATH = BASE_DIR / "hamster.mp4"
CSV_PATH = BASE_DIR / "activity_log.csv"

# Keep the cage. Paint the room and the frame edges black.
CAGE_X0, CAGE_X1 = 0.08, 0.85
CAGE_Y0, CAGE_Y1 = 0.03, 0.97

# Zones are fractions of the full frame: (x0, x1, y0, y1). Colors are BGR.
# Toilet is the clear sand case. Sleep is the wooden house at the lower right.
ZONES = (
    {"name": "Toilet", "span": (0.13, 0.45, 0.09, 0.46), "color": (255, 0, 255)},
    {"name": "Sleep", "span": (0.47, 0.85, 0.55, 0.98), "color": (180, 0, 180)},
    {"name": "Wheel", "span": (0.00, 0.46, 0.45, 0.99), "color": (0, 140, 255)},
    {"name": "Food", "span": (0.48, 0.66, 0.12, 0.43), "color": (0, 255, 255)},
    {"name": "Water", "span": (0.66, 0.85, 0.02, 0.48), "color": (255, 0, 0)},
)

# Left side of the wooden house, including the round entrance.
SLEEP_ENTRANCE = (0.40, 0.52, 0.52, 0.80)

# Outside motion must continue this long before a house stay ends.
SLEEP_EXIT_SECONDS = 0.5

# A house stay counts as sleep only after the hamster has not come out this long.
SLEEP_THRESHOLD_SECONDS = 600

# Food, Water, and Toilet count only after the green-box center stays inside this long.
FOOD_STAY_SECONDS = 5.0
WATER_STAY_SECONDS = 5.0
TOILET_STAY_SECONDS = 5.0

# Wheel counts as running only when the center is inside and the wheel area
# itself keeps changing for this long. Sitting still on the wheel does not count.
WHEEL_RUN_SECONDS = 10.0
WHEEL_PIXEL_DELTA = 25
# Pixels inside the wheel that must change by WHEEL_PIXEL_DELTA. Stillness stays below this.
WHEEL_MOTION_MIN_PIXELS = 200

# After one count is confirmed, the same zone cannot count again until this passes.
COOLDOWN_SECONDS = 600

STAY_SECONDS = {
    "Toilet": TOILET_STAY_SECONDS,
    "Food": FOOD_STAY_SECONDS,
    "Water": WATER_STAY_SECONDS,
    "Wheel": WHEEL_RUN_SECONDS,
}

# Ignore tiny speckles. A blob must cover at least this fraction of the cage.
MIN_MOTION_AREA_RATIO = 0.002

# Show the whole frame, including the black border, at this width.
DISPLAY_WIDTH = 960


def point_in_rect(px, py, rect):
    x, y, w, h = rect
    return x <= px <= x + w and y <= py <= y + h


def update_stay(stat, inside, fps, threshold, frame_index):
    """Count a visit only after a continuous stay. Then cool down that zone."""
    same_counted_stay = stat["in_stay"] and stat["counted"]
    if frame_index < stat["cooldown_until"] and not same_counted_stay:
        inside = False
    if inside:
        if not stat["in_stay"]:
            stat["in_stay"] = True
            stat["pending_frames"] = 0
            stat["counted"] = False
        stat["pending_frames"] += 1
        pending_seconds = stat["pending_frames"] / fps
        if not stat["counted"] and pending_seconds >= threshold:
            stat["visits"] += 1
            stat["frames"] += stat["pending_frames"]
            stat["counted"] = True
            stat["cooldown_until"] = frame_index + COOLDOWN_SECONDS * fps
        elif stat["counted"]:
            stat["frames"] += 1
    elif stat["in_stay"]:
        stat["in_stay"] = False
        stat["pending_frames"] = 0
        stat["counted"] = False


def fraction_rect(width, height, x0, x1, y0, y1):
    """Convert frame fractions to a pixel rectangle (x, y, w, h)."""
    left = int(width * x0)
    right = int(width * x1)
    top = int(height * y0)
    bottom = int(height * y1)
    return left, top, right - left, bottom - top


def cage_bounds(width, height):
    left = int(width * CAGE_X0)
    right = int(width * CAGE_X1)
    top = int(height * CAGE_Y0)
    bottom = int(height * CAGE_Y1)
    return left, top, right, bottom


def mask_outside_cage(frame, cage):
    left, top, right, bottom = cage
    frame[:top, :] = 0
    frame[bottom:, :] = 0
    frame[:, :left] = 0
    frame[:, right:] = 0


def motion_boxes(prev_gray, gray, cage, min_area):
    """Green boxes, plus the center of the largest green box."""
    left, top, _, _ = cage
    diff = cv2.absdiff(prev_gray, gray)
    _, thresh = cv2.threshold(diff, WHEEL_PIXEL_DELTA, 255, cv2.THRESH_BINARY)
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
    thresh = cv2.morphologyEx(thresh, cv2.MORPH_OPEN, kernel, iterations=1)
    thresh = cv2.dilate(thresh, kernel, iterations=2)
    contours, _ = cv2.findContours(thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

    boxes = []
    for contour in contours:
        if cv2.contourArea(contour) < min_area:
            continue
        x, y, w, h = cv2.boundingRect(contour)
        boxes.append((left + x, top + y, w, h))
    center = None
    if boxes:
        x, y, w, h = max(boxes, key=lambda box: box[2] * box[3])
        center = (x + w / 2, y + h / 2)
    return boxes, center


def zone_changed_pixels(prev_gray, gray, cage, rect):
    """How many pixels inside one zone changed since the previous frame."""
    left, top, _, _ = cage
    x, y, w, h = rect
    x0 = max(0, x - left)
    y0 = max(0, y - top)
    x1 = min(gray.shape[1], x + w - left)
    y1 = min(gray.shape[0], y + h - top)
    if x1 <= x0 or y1 <= y0:
        return 0
    diff = cv2.absdiff(prev_gray[y0:y1, x0:x1], gray[y0:y1, x0:x1])
    return int((diff >= WHEEL_PIXEL_DELTA).sum())


def draw_zone(frame, rect, color, label):
    x, y, w, h = rect
    cv2.rectangle(frame, (x, y), (x + w, y + h), color, 2)
    cv2.putText(
        frame,
        label,
        (x + 8, y + 28),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.7,
        color,
        2,
        cv2.LINE_AA,
    )


def draw_status(frame, activity_seconds, stats):
    by_name = {stat["name"]: stat for stat in stats}
    food = by_name["Food"]
    water = by_name["Water"]
    wheel = by_name["Wheel"]
    toilet = by_name["Toilet"]
    sleep = by_name["Sleep"]
    # Stay in the top rim so the boxes on the cage remain visible.
    lines = [
        f"Activity {activity_seconds:.1f}s    Press q to quit",
        f"Food {food['visits']} / {food['seconds']:.1f}s   Water {water['visits']} / {water['seconds']:.1f}s   Wheel {wheel['visits']} / {wheel['seconds']:.1f}s",
        f"Toilet {toilet['visits']} / {toilet['seconds']:.1f}s   Sleep {sleep['visits']} / {sleep['seconds']:.1f}s",
    ]
    line_h = 22
    panel_w = 560
    panel_h = 12 + line_h * len(lines)
    cv2.rectangle(frame, (8, 8), (8 + panel_w, 8 + panel_h), (0, 0, 0), -1)
    for index, line in enumerate(lines):
        cv2.putText(
            frame,
            line,
            (16, 28 + index * line_h),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.55,
            (255, 255, 255),
            2,
            cv2.LINE_AA,
        )


def save_log(activity_seconds, stats):
    rows = [
        {
            "zone": "Total activity",
            "visits": "",
            "dwell_seconds": round(activity_seconds, 2),
        }
    ]
    for stat in stats:
        rows.append(
            {
                "zone": stat["name"],
                "visits": stat["visits"],
                "dwell_seconds": round(stat["seconds"], 2),
            }
        )
    log = pd.DataFrame(rows)
    log.to_csv(CSV_PATH, index=False, encoding="utf-8")
    print(f"Saved {CSV_PATH}")
    print(log.to_string(index=False))


def main():
    if not VIDEO_PATH.is_file():
        print(f"Video not found: {VIDEO_PATH}")
        print("Put hamster.mp4 in the same folder as tracker.py, then run again.")
        return

    cap = cv2.VideoCapture(str(VIDEO_PATH))
    if not cap.isOpened():
        print(f"Could not open video: {VIDEO_PATH}")
        return

    fps = cap.get(cv2.CAP_PROP_FPS)
    if not fps or fps <= 1:
        fps = 30.0

    prev_gray = None
    activity_frames = 0
    frame_index = 0
    last_center = None
    stats = [
        {
            "name": zone["name"],
            "visits": 0,
            "frames": 0,
            "active": False,
            "away_frames": 0,
            "last_in_house": False,
            "outside_frames": 0,
            "in_stay": False,
            "pending_frames": 0,
            "counted": False,
            "cooldown_until": 0,
        }
        for zone in ZONES
    ]
    window = "Hamster Tracker"
    showing = True

    try:
        while True:
            ok, frame = cap.read()
            if not ok:
                break

            height, width = frame.shape[:2]
            cage = cage_bounds(width, height)
            zone_rects = [
                fraction_rect(width, height, *zone["span"]) for zone in ZONES
            ]
            cage_area = (cage[2] - cage[0]) * (cage[3] - cage[1])
            min_area = max(400, int(cage_area * MIN_MOTION_AREA_RATIO))

            left, top, right, bottom = cage
            cage_bgr = frame[top:bottom, left:right]
            gray = cv2.cvtColor(cage_bgr, cv2.COLOR_BGR2GRAY)
            gray = cv2.GaussianBlur(gray, (21, 21), 0)

            boxes = []
            center = None
            if prev_gray is not None:
                boxes, center = motion_boxes(prev_gray, gray, cage, min_area)
            if center is not None:
                last_center = center

            wheel_index = next(i for i, zone in enumerate(ZONES) if zone["name"] == "Wheel")
            wheel_motion = 0
            if prev_gray is not None:
                wheel_motion = zone_changed_pixels(
                    prev_gray, gray, cage, zone_rects[wheel_index]
                )
            prev_gray = gray

            if boxes:
                activity_frames += 1

            sleep_index = next(i for i, zone in enumerate(ZONES) if zone["name"] == "Sleep")
            sleep_rect = zone_rects[sleep_index]
            entrance_rect = fraction_rect(width, height, *SLEEP_ENTRANCE)
            sleep_stat = stats[sleep_index]

            if center is not None:
                at_house = point_in_rect(center[0], center[1], sleep_rect) or point_in_rect(
                    center[0], center[1], entrance_rect
                )
                if at_house:
                    sleep_stat["outside_frames"] = 0
                    sleep_stat["last_in_house"] = True
                else:
                    sleep_stat["outside_frames"] += 1
                    if sleep_stat["outside_frames"] >= SLEEP_EXIT_SECONDS * fps:
                        sleep_stat["last_in_house"] = False
            # No motion: keep the last place. Sleep continues only after a house entry.

            update_stay(
                sleep_stat,
                sleep_stat["last_in_house"],
                fps,
                SLEEP_THRESHOLD_SECONDS,
                frame_index,
            )

            for stat, rect, zone in zip(stats, zone_rects, ZONES):
                if zone["name"] == "Sleep":
                    continue
                if zone["name"] == "Wheel":
                    # Running only: the center is inside and the wheel is still moving.
                    inside = (
                        center is not None
                        and point_in_rect(center[0], center[1], rect)
                        and wheel_motion >= WHEEL_MOTION_MIN_PIXELS
                    )
                else:
                    # Stay uses the center, including the last center while the hamster is still.
                    place = center if center is not None else last_center
                    inside = place is not None and point_in_rect(place[0], place[1], rect)
                update_stay(stat, inside, fps, STAY_SECONDS[zone["name"]], frame_index)

            frame_index += 1

            view = frame.copy()
            mask_outside_cage(view, cage)
            for box in boxes:
                x, y, w, h = box
                cv2.rectangle(view, (x, y), (x + w, y + h), (0, 255, 0), 2)
            if center is not None:
                cv2.circle(view, (int(center[0]), int(center[1])), 6, (0, 255, 0), -1)
            for zone, rect in zip(ZONES, zone_rects):
                draw_zone(view, rect, zone["color"], zone["name"])
            entrance = fraction_rect(width, height, *SLEEP_ENTRANCE)
            ex, ey, ew, eh = entrance
            cv2.rectangle(view, (ex, ey), (ex + ew, ey + eh), (180, 0, 180), 1)

            live_stats = [
                {
                    "name": stat["name"],
                    "visits": stat["visits"],
                    "seconds": stat["frames"] / fps,
                }
                for stat in stats
            ]
            draw_status(view, activity_frames / fps, live_stats)

            scale = DISPLAY_WIDTH / view.shape[1]
            shown = cv2.resize(
                view,
                (DISPLAY_WIDTH, max(1, int(round(view.shape[0] * scale)))),
                interpolation=cv2.INTER_AREA,
            )
            if showing:
                try:
                    cv2.imshow(window, shown)
                    key = cv2.waitKey(1) & 0xFF
                    if key == ord("q"):
                        break
                    if cv2.getWindowProperty(window, cv2.WND_PROP_VISIBLE) < 1:
                        showing = False
                        cv2.destroyAllWindows()
                except cv2.error:
                    showing = False
    finally:
        cap.release()
        cv2.destroyAllWindows()

    save_log(
        activity_frames / fps,
        [
            {
                "name": stat["name"],
                "visits": stat["visits"],
                "seconds": stat["frames"] / fps,
            }
            for stat in stats
        ],
    )


if __name__ == "__main__":
    main()

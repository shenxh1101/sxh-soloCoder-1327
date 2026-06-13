from game.constants import (
    SEASONS, DAYS_PER_SEASON, DAY_DURATION_SEC,
    DAY_START_HOUR, NIGHT_START_HOUR, SEASON_NAMES_CN
)


class TimeManager:
    """管理游戏内时间：时/分、日、季、年，并提供昼夜判定。"""

    def __init__(self):
        # 世界时间（小时，0-24为1天）
        self.hour = DAY_START_HOUR
        self.day = 1              # 1..DAYS_PER_SEASON
        self.season_idx = 0       # 0=spring
        self.year = 1
        # 一天内部累积时间（秒）
        self._elapsed_in_day = 0.0
        # 回调：当日结束 / 当小时变化
        self.day_passed_events = []
        self.hour_passed_events = []
        self.season_passed_events = []
        self.year_passed_events = []

    # ---------- 查询接口 ----------
    @property
    def season(self):
        return SEASONS[self.season_idx]

    @property
    def season_name_cn(self):
        return SEASON_NAMES_CN[self.season]

    @property
    def is_day(self):
        return DAY_START_HOUR <= self.hour < NIGHT_START_HOUR

    @property
    def is_night(self):
        return not self.is_day

    @property
    def daylight_ratio(self):
        """返回 0~1 的亮度，白天=1，夜晚=0"""
        if self.is_night:
            return 0.25
        # 清晨淡入 / 傍晚淡出
        if self.hour < DAY_START_HOUR + 1:
            return 0.25 + 0.75 * (self.hour - DAY_START_HOUR)
        if self.hour >= NIGHT_START_HOUR - 1:
            return 0.25 + 0.75 * (NIGHT_START_HOUR - self.hour)
        return 1.0

    def format_time(self):
        h = int(self.hour)
        m = int((self.hour - h) * 60)
        return f"{h:02d}:{m:02d}"

    def format_date(self):
        return f"第{self.year}年 {self.season_name_cn} {self.day}日"

    # ---------- 主更新 ----------
    def update(self, dt, speed=1.0):
        """dt: 真实秒，speed: 时间流速倍率"""
        self._elapsed_in_day += dt * speed
        hours_per_day = 24.0
        seconds_per_hour = DAY_DURATION_SEC / hours_per_day
        new_hour_float = DAY_START_HOUR + self._elapsed_in_day / seconds_per_hour

        # 处理小时变更回调
        old_hour_int = int(self.hour)
        self.hour = new_hour_float
        if self.hour >= 24:
            # 新的一天
            while self.hour >= 24:
                self.hour -= 24
                self._elapsed_in_day -= DAY_DURATION_SEC
                self._advance_day()
        new_hour_int = int(self.hour)
        if new_hour_int != old_hour_int:
            self._trigger_hour_events(new_hour_int)

    # ---------- 推进 ----------
    def _advance_day(self):
        self.day += 1
        for cb in list(self.day_passed_events):
            cb(self)
        if self.day > DAYS_PER_SEASON:
            self.day = 1
            self._advance_season()

    def _advance_season(self):
        self.season_idx = (self.season_idx + 1) % 4
        for cb in list(self.season_passed_events):
            cb(self)
        if self.season_idx == 0:
            self.year += 1
            for cb in list(self.year_passed_events):
                cb(self)

    def _trigger_hour_events(self, hour_int):
        for cb in list(self.hour_passed_events):
            cb(self, hour_int)

    # ---------- 注册回调 ----------
    def on_day_passed(self, cb):
        self.day_passed_events.append(cb)

    def on_hour_passed(self, cb):
        self.hour_passed_events.append(cb)

    def on_season_passed(self, cb):
        self.season_passed_events.append(cb)

    def on_year_passed(self, cb):
        self.year_passed_events.append(cb)

    # ---------- 序列化 ----------
    def to_dict(self):
        return {
            "hour": self.hour,
            "day": self.day,
            "season_idx": self.season_idx,
            "year": self.year,
            "_elapsed_in_day": self._elapsed_in_day,
        }

    def load_dict(self, d):
        self.hour = d.get("hour", DAY_START_HOUR)
        self.day = d.get("day", 1)
        self.season_idx = d.get("season_idx", 0)
        self.year = d.get("year", 1)
        self._elapsed_in_day = d.get("_elapsed_in_day", 0.0)

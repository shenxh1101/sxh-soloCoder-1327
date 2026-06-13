import random
from game.constants import (
    WEATHERS, WEATHER_NAMES_CN,
    WEATHER_GROWTH_MULTIPLIER, WEATHER_WITHER_CHANCE, WEATHER_WATER_AMOUNT,
    pick_weather_for_season
)


class WeatherManager:
    """天气系统：每日开始时选择天气，查询天气对作物/玩家的影响。"""

    def __init__(self, time_mgr):
        self.time_mgr = time_mgr
        self.current = "sunny"
        self.today_weather_set = False
        time_mgr.on_day_passed(self._on_day_passed)
        time_mgr.on_season_passed(self._on_season_passed)
        # 立即设置一次（季节第一天）
        self._roll_weather()

    # ---------- 事件 ----------
    def _on_day_passed(self, tm):
        self.today_weather_set = False
        self._roll_weather()

    def _on_season_passed(self, tm):
        # 换季时再刷新一次
        self._roll_weather()

    def _roll_weather(self):
        if self.today_weather_set:
            return
        self.current = pick_weather_for_season(self.time_mgr.season)
        self.today_weather_set = True

    # ---------- 查询 ----------
    @property
    def name_cn(self):
        return WEATHER_NAMES_CN.get(self.current, "未知")

    @property
    def growth_multiplier(self):
        return WEATHER_GROWTH_MULTIPLIER.get(self.current, 1.0)

    @property
    def wither_chance_per_hour(self):
        """每小时基础枯萎概率（还受缺水等影响）"""
        return WEATHER_WITHER_CHANCE.get(self.current, 0.0)

    @property
    def natural_water_amount(self):
        """雨天自动浇水的水量"""
        return WEATHER_WATER_AMOUNT.get(self.current, 0)

    def is_raining(self):
        return self.current == "rainy"

    def is_drought(self):
        return self.current == "drought"

    def is_frost(self):
        return self.current == "frost"

    def is_sunny(self):
        return self.current == "sunny"

    # ---------- 序列化 ----------
    def to_dict(self):
        return {
            "current": self.current,
            "today_weather_set": self.today_weather_set,
        }

    def load_dict(self, d):
        self.current = d.get("current", "sunny")
        self.today_weather_set = d.get("today_weather_set", False)

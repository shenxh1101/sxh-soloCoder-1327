import random
from game.constants import CROPS


class Crop:
    """单株作物的状态对象，由 Tile 持有。"""

    Withered = "withered"  # 枯萎
    Burnt = "burnt"        # 烧苗

    def __init__(self, crop_id):
        self.crop_id = crop_id
        data = CROPS[crop_id]
        self.growth_progress = 0.0      # 0.0 ~ 1.0 (成熟)
        self.stage = 0                  # 0..stages-1
        self.max_harvests_left = data["max_harvests"]
        self.reharvest_timer = 0
        self.fertilized_today = 0       # 今日施肥次数（防烧苗）
        self.water_received_today = 0   # 今日已浇水次数
        self.water_need_yesterday = 0
        self.is_withered = False
        self.is_burnt = False
        self.health = 100.0             # 0~100

    # ---------- 便捷查询 ----------
    @property
    def data(self):
        return CROPS[self.crop_id]

    @property
    def is_mature(self):
        return (not self.is_withered) and (not self.is_burnt) and self.growth_progress >= 1.0

    @property
    def is_seedling(self):
        return self.stage == 0

    @property
    def is_dead(self):
        return self.is_withered or self.is_burnt

    # ---------- 生长/更新 ----------
    def grow_hour(self, growth_mult, water_today, water_need):
        """每小时推进：基于当日已浇水情况和天气成长乘数进行生长。"""
        if self.is_dead or self.is_mature:
            return
        # 缺水严重：生长降速甚至枯萎概率
        water_sat = 1.0
        if water_need > 0:
            water_sat = min(1.0, water_today / water_need)
        water_mult = 0.2 + 0.8 * water_sat
        effective_mult = growth_mult * water_mult
        if effective_mult <= 0:
            return
        stages = self.data["stages"]
        growth_days = self.data["growth_days"]
        per_hour_progress = 1.0 / (growth_days * 24.0)
        self.growth_progress += per_hour_progress * effective_mult
        if self.growth_progress < 0:
            self.growth_progress = 0
        if self.growth_progress > 1.0:
            self.growth_progress = 1.0
        # 计算阶段
        new_stage = min(stages - 1, int(self.growth_progress * stages))
        if new_stage != self.stage:
            self.stage = new_stage

    def apply_fertilizer(self, streak_count, burn_threshold):
        """应用一次肥料；返回是否烧苗。"""
        if self.is_dead:
            return False
        # 施肥对生长的即时加成（推进一步）
        stages = self.data["stages"]
        growth_days = self.data["growth_days"]
        boost = (1.0 / (growth_days * 24.0)) * 48.0 * (self.data["fertilizer_benefit"] - 1.0 + 1.0)
        if not self.is_mature:
            self.growth_progress = min(1.0, self.growth_progress + boost)
            new_stage = min(stages - 1, int(self.growth_progress * stages))
            self.stage = new_stage
        self.fertilized_today += 1
        # 连续施肥过多 → 烧苗
        if streak_count >= burn_threshold:
            self.is_burnt = True
            return True
        return False

    def mark_watered(self, amount=1):
        self.water_received_today += amount

    def try_wither(self, chance_extra=0.0):
        if self.is_dead:
            return False
        p = chance_extra
        # 缺水：如果今日水分严重不足，提高枯萎概率
        need = self.data["water_need"]
        if need > 0 and self.water_received_today < need:
            p += 0.015 * (need - self.water_received_today)
        if random.random() < p:
            self.is_withered = True
            return True
        return False

    # ---------- 收获/再收获 ----------
    def can_harvest(self):
        if self.is_dead:
            return False
        if self.max_harvests_left <= 0:
            return False
        return self.is_mature

    def do_harvest(self):
        """返回收获数量（默认1），并处理多次收获逻辑。"""
        if not self.can_harvest():
            return None
        self.max_harvests_left -= 1
        base_yield = 1
        data = self.data
        if data["max_harvests"] > 1 and self.max_harvests_left > 0:
            # 多次收获作物：把 progress 重置到刚成熟之前
            self.growth_progress = 0.85
            self.stage = data["stages"] - 1
            self.reharvest_timer = data.get("reharvest_days", 2)
        else:
            # 最后一次：作物清空
            self.growth_progress = 1.0  # 标记已采完，外部会删除
        return base_yield

    # ---------- 日结算 ----------
    def on_day_passed(self, water_need):
        """每日结束：结算浇水需求，若昨日没浇够，可能导致生长延后。"""
        # 昨日浇水不够：累积水分缺失 → 减少健康
        if water_need > self.water_received_today:
            shortage = water_need - self.water_received_today
            self.health -= min(25.0, shortage * 10.0)
            if self.health < 0:
                self.health = 0
                self.is_withered = True
        else:
            self.health = min(100.0, self.health + 8.0)
        # 清理日计数
        self.water_need_yesterday = self.water_received_today
        self.water_received_today = 0
        self.fertilized_today = 0
        # 多次收获倒计时
        if self.reharvest_timer > 0:
            self.reharvest_timer -= 1
            if self.reharvest_timer <= 0 and self.max_harvests_left > 0:
                self.growth_progress = 1.0
                self.stage = self.data["stages"] - 1

    # ---------- 序列化 ----------
    def to_dict(self):
        return {
            "crop_id": self.crop_id,
            "growth_progress": self.growth_progress,
            "stage": self.stage,
            "max_harvests_left": self.max_harvests_left,
            "reharvest_timer": self.reharvest_timer,
            "fertilized_today": self.fertilized_today,
            "water_received_today": self.water_received_today,
            "water_need_yesterday": self.water_need_yesterday,
            "is_withered": self.is_withered,
            "is_burnt": self.is_burnt,
            "health": self.health,
        }

    @classmethod
    def from_dict(cls, d):
        inst = cls(d["crop_id"])
        inst.growth_progress = d.get("growth_progress", 0.0)
        inst.stage = d.get("stage", 0)
        inst.max_harvests_left = d.get("max_harvests_left", inst.data["max_harvests"])
        inst.reharvest_timer = d.get("reharvest_timer", 0)
        inst.fertilized_today = d.get("fertilized_today", 0)
        inst.water_received_today = d.get("water_received_today", 0)
        inst.water_need_yesterday = d.get("water_need_yesterday", 0)
        inst.is_withered = d.get("is_withered", False)
        inst.is_burnt = d.get("is_burnt", False)
        inst.health = d.get("health", 100.0)
        return inst

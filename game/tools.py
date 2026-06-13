from game.constants import TOOLS


class ToolManager:
    """管理 4 种工具的等级、升级、容量等。"""

    def __init__(self, start_levels=None):
        self.levels = dict(start_levels or {
            "hoe": 1, "water_can": 1, "sickle": 1, "axe": 1,
        })
        # 水壶当前水量（运行时状态，不存盘可以，这里一起存）
        self.water_amount = self.get("water_can")["capacity"]

    def get(self, tool_id):
        """返回当前等级的完整属性字典。"""
        data = TOOLS[tool_id]
        lvl = self.levels.get(tool_id, 1)
        # 找到对应等级
        for lv in data["levels"]:
            if lv["level"] == lvl:
                return dict(lv)
        return dict(data["levels"][0])

    def tool_cn_name(self, tool_id):
        return TOOLS[tool_id]["cn_name"]

    def next_level_info(self, tool_id):
        """返回 (next_level_dict or None, upgrade_cost)。"""
        data = TOOLS[tool_id]
        cur = self.levels.get(tool_id, 1)
        for lv in data["levels"]:
            if lv["level"] == cur + 1:
                return (lv, lv["upgrade_cost"])
        return (None, 0)

    def can_upgrade(self, tool_id, gold):
        info, cost = self.next_level_info(tool_id)
        return info is not None and gold >= cost

    def upgrade(self, tool_id, gold):
        """返回 (ok, cost, desc)。"""
        info, cost = self.next_level_info(tool_id)
        if info is None:
            return (False, 0, "已满级")
        if gold < cost:
            return (False, cost, "金币不足")
        self.levels[tool_id] = info["level"]
        # 升级水壶时把水补满
        if tool_id == "water_can":
            self.water_amount = self.get("water_can")["capacity"]
        return (True, cost, f"{TOOLS[tool_id]['cn_name']} 升级到 Lv.{info['level']}")

    # ---------- 水壶容量 ----------
    def refill_water(self):
        cap = self.get("water_can")["capacity"]
        filled = cap - self.water_amount
        self.water_amount = cap
        return filled

    def consume_water(self, amount=1):
        """消耗 amount 水量；返回实际消耗。"""
        take = min(self.water_amount, amount)
        self.water_amount -= take
        return take

    # ---------- 序列化 ----------
    def to_dict(self):
        return {
            "levels": self.levels,
            "water_amount": self.water_amount,
        }

    def load_dict(self, d):
        self.levels = d.get("levels", self.levels)
        self.water_amount = d.get("water_amount", self.get("water_can")["capacity"])

import random
from game.constants import (
    CROPS, ANIMALS, BASE_PRICES,
    MARKET_FLUCT_MIN, MARKET_FLUCT_MAX
)


# 物品中文名查询
def _item_cn_name(item_id):
    if item_id.endswith("_seed"):
        cid = item_id[:-5]
        if cid in CROPS:
            return CROPS[cid]["cn_name"] + "种子"
    if item_id in CROPS:
        return CROPS[item_id]["cn_name"]
    for aid, data in ANIMALS.items():
        if data["product"] == item_id:
            return data["product_name"]
    if item_id == "fertilizer":
        return "肥料"
    if item_id == "animal_feed":
        return "饲料"
    return item_id


class Market:
    """市场：提供当日价格波动、买卖物品、种子/肥料/饲料购买。"""

    def __init__(self, time_mgr):
        self.time_mgr = time_mgr
        # 每种物品的价格乘数
        self.price_multipliers = {}
        # 固定销售品类：所有作物 + 动物产品
        self.all_items = list(BASE_PRICES.keys())
        # 种子/肥料/饲料 固定售价（不波动）
        self.fixed_buy_prices = {}
        for cid, data in CROPS.items():
            self.fixed_buy_prices[f"{cid}_seed"] = data["seed_cost"]
        self.fixed_buy_prices["fertilizer"] = 15
        self.fixed_buy_prices["animal_feed"] = 5
        self._roll_daily_prices()
        time_mgr.on_day_passed(lambda tm: self._roll_daily_prices())

    # ---------- 价格 ----------
    def _roll_daily_prices(self):
        for it in self.all_items:
            self.price_multipliers[it] = round(
                random.uniform(MARKET_FLUCT_MIN, MARKET_FLUCT_MAX), 2
            )

    def get_sell_price(self, item_id, qty=1, extra_bonus=0.0):
        base = BASE_PRICES.get(item_id)
        if base is None:
            return 0
        mult = self.price_multipliers.get(item_id, 1.0)
        unit = int(base * mult * (1.0 + extra_bonus))
        return max(1, unit) * qty

    def get_buy_price(self, item_id, qty=1):
        """购买价格：种子/肥料/饲料是固定价；其他不允许购买。"""
        if item_id in self.fixed_buy_prices:
            return self.fixed_buy_prices[item_id] * qty
        return None

    def sell_price_label(self, item_id):
        base = BASE_PRICES.get(item_id)
        if base is None:
            return "-"
        mult = self.price_multipliers.get(item_id, 1.0)
        flag = ""
        if mult >= 1.3:
            flag = " (高价!)"
        elif mult <= 0.8:
            flag = " (低价)"
        return f"{int(base * mult)}金/个{flag}"

    def cn_name(self, item_id):
        return _item_cn_name(item_id)

    # ---------- 交易 ----------
    def sell_from_inventory(self, inventory, item_id, qty, extra_bonus=0.0):
        """卖出；返回 (收入金币, 是否成功, 说明)。"""
        have = inventory.get(item_id, 0)
        if have <= 0:
            return (0, False, "没有该物品")
        sell_qty = min(have, qty)
        if sell_qty <= 0:
            return (0, False, "数量不足")
        price = self.get_sell_price(item_id, sell_qty, extra_bonus)
        inventory[item_id] = have - sell_qty
        if inventory[item_id] <= 0:
            del inventory[item_id]
        return (price, True, f"卖出 {_item_cn_name(item_id)} x{sell_qty}，收入 {price} 金")

    def buy_to_inventory(self, inventory, gold, item_id, qty):
        """买入；返回 (花费金币, 是否成功, 说明)。"""
        unit = self.get_buy_price(item_id, 1)
        if unit is None:
            return (0, False, "该物品无法购买")
        total = unit * qty
        if gold < total:
            return (0, False, "金币不足")
        inventory[item_id] = inventory.get(item_id, 0) + qty
        return (total, True, f"购入 {_item_cn_name(item_id)} x{qty}，花费 {total} 金")

    # ---------- 序列化 ----------
    def to_dict(self):
        return {
            "price_multipliers": self.price_multipliers,
        }

    def load_dict(self, d):
        self.price_multipliers = d.get("price_multipliers", {})
        for it in self.all_items:
            if it not in self.price_multipliers:
                self.price_multipliers[it] = 1.0

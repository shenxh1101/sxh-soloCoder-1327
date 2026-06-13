import random
from game.constants import (
    FARM_COLS, FARM_ROWS, FARM_START_X, FARM_START_Y, FARM_TILE,
    MAX_FARM_COLS, MAX_FARM_ROWS, EXPAND_COST,
    CROPS, FERTILIZER_COST, FERTILIZER_APPLY_BURN_STREAK
)
from game.crop import Crop


class Tile:
    """一个农田格子。"""

    EMPTY = "empty"         # 草地/未开垦
    TILLED = "tilled"       # 已锄
    ROCK = "rock"           # 石块（需斧头）
    WEED = "weed"           # 杂草（需斧头/镰刀）

    def __init__(self, x, y, state=EMPTY):
        self.gx = x              # grid x
        self.gy = y
        self.state = state
        self.crop = None         # Crop 对象
        self.water_level = 0     # 当日浇水次数
        self.fertilizer_streak = 0  # 连续对这格施肥次数
        self.occupant_building = None  # 若被建筑占用

    @property
    def is_tilled(self):
        return self.state == Tile.TILLED

    @property
    def has_crop(self):
        return self.crop is not None

    def can_plant(self, crop_id, season):
        data = CROPS.get(crop_id)
        if not data:
            return False
        if not self.is_tilled or self.has_crop:
            return False
        if season not in data["seasons"]:
            return False
        return True

    def plant(self, crop_id):
        self.crop = Crop(crop_id)

    def clear_dead_crop(self):
        if self.crop and self.crop.is_dead:
            self.crop = None
            return True
        return False

    def remove_crop(self):
        self.crop = None

    # ---------- 序列化 ----------
    def to_dict(self):
        return {
            "gx": self.gx,
            "gy": self.gy,
            "state": self.state,
            "crop": self.crop.to_dict() if self.crop else None,
            "water_level": self.water_level,
            "fertilizer_streak": self.fertilizer_streak,
        }

    @classmethod
    def from_dict(cls, d):
        t = cls(d["gx"], d["gy"], d.get("state", Tile.EMPTY))
        t.water_level = d.get("water_level", 0)
        t.fertilizer_streak = d.get("fertilizer_streak", 0)
        if d.get("crop"):
            t.crop = Crop.from_dict(d["crop"])
        return t


class Farm:
    """农田网格。"""

    def __init__(self, time_mgr, weather_mgr):
        self.time_mgr = time_mgr
        self.weather_mgr = weather_mgr
        self.cols = FARM_COLS
        self.rows = FARM_ROWS
        self.tiles = {}
        self._init_tiles()
        time_mgr.on_hour_passed(self._on_hour_passed)
        time_mgr.on_day_passed(self._on_day_passed)
        time_mgr.on_season_passed(self._on_season_passed)

    def _init_tiles(self):
        self.tiles = {}
        for y in range(self.rows):
            for x in range(self.cols):
                t = Tile(x, y, Tile.EMPTY)
                # 初始一些石块/杂草，增加开垦难度
                r = random.random()
                if r < 0.05:
                    t.state = Tile.ROCK
                elif r < 0.15:
                    t.state = Tile.WEED
                self.tiles[(x, y)] = t

    # ---------- 坐标 ----------
    def tile_rect(self, gx, gy):
        return (
            FARM_START_X + gx * FARM_TILE,
            FARM_START_Y + gy * FARM_TILE,
            FARM_TILE,
            FARM_TILE,
        )

    def point_to_grid(self, px, py):
        gx = int((px - FARM_START_X) / FARM_TILE)
        gy = int((py - FARM_START_Y) / FARM_TILE)
        if (gx, gy) in self.tiles:
            return (gx, gy)
        return None

    # ---------- 查询 ----------
    def in_bounds(self, gx, gy):
        return 0 <= gx < self.cols and 0 <= gy < self.rows

    def get_tile(self, gx, gy):
        return self.tiles.get((gx, gy))

    # ---------- 操作 ----------
    def till_tile(self, gx, gy):
        t = self.get_tile(gx, gy)
        if not t:
            return False
        if t.occupant_building:
            return False
        if t.state in (Tile.EMPTY, Tile.WEED):
            t.state = Tile.TILLED
            return True
        if t.state == Tile.ROCK:
            return False
        return False

    def clear_rock_weed(self, gx, gy):
        """斧头清理石块/杂草。返回是否清掉了东西。"""
        t = self.get_tile(gx, gy)
        if not t:
            return False
        if t.state == Tile.ROCK:
            t.state = Tile.EMPTY
            return True
        if t.state == Tile.WEED:
            t.state = Tile.EMPTY
            return True
        # 如果有死作物，也顺手清掉
        if t.has_crop and t.crop.is_dead:
            t.remove_crop()
            return True
        return False

    def water_tile(self, gx, gy, amount=1):
        t = self.get_tile(gx, gy)
        if not t:
            return False
        if t.occupant_building:
            return False
        t.water_level += amount
        if t.has_crop and not t.crop.is_dead:
            t.crop.mark_watered(amount)
        return True

    def fertilize_tile(self, gx, gy):
        """施肥。返回 (success:bool, burnt:bool)"""
        t = self.get_tile(gx, gy)
        if not t or not t.has_crop or t.crop.is_dead:
            return (False, False)
        t.fertilizer_streak += 1
        burnt = t.crop.apply_fertilizer(t.fertilizer_streak, FERTILIZER_APPLY_BURN_STREAK)
        return (True, burnt)

    def plant_seed(self, gx, gy, crop_id):
        t = self.get_tile(gx, gy)
        if not t:
            return False
        if not t.can_plant(crop_id, self.time_mgr.season):
            return False
        t.plant(crop_id)
        t.fertilizer_streak = 0
        return True

    def harvest_tile(self, gx, gy, sell_bonus=0.0):
        """收割某格。返回 list[(crop_id, count)] 或 []。"""
        results = []
        t = self.get_tile(gx, gy)
        if not t or not t.has_crop:
            return results
        if not t.crop.can_harvest():
            return results
        cid = t.crop.crop_id
        qty = t.crop.do_harvest()
        if qty is None:
            return results
        # 多次收获作物最后一次采完之后移除
        if t.crop.max_harvests_left <= 0:
            t.remove_crop()
            t.fertilizer_streak = 0
        results.append((cid, qty))
        return results

    def apply_rain_watering(self):
        """雨天全局浇水。"""
        amt = self.weather_mgr.natural_water_amount
        if amt <= 0:
            return
        for t in self.tiles.values():
            self.water_tile(t.gx, t.gy, amt)

    # ---------- 扩展土地 ----------
    def expand_cost(self):
        """当前扩地价格，随已扩展次数上升。"""
        expansions = (self.cols - FARM_COLS) + (self.rows - FARM_ROWS)
        return int(EXPAND_COST * (1.0 + expansions * 0.6))

    def can_expand(self):
        return self.cols < MAX_FARM_COLS or self.rows < MAX_FARM_ROWS

    def expand(self, gold_available):
        """尝试扩展，返回 (ok, cost)。优先扩列再扩行。"""
        if not self.can_expand():
            return (False, 0)
        cost = self.expand_cost()
        if gold_available < cost:
            return (False, cost)
        if self.cols < MAX_FARM_COLS:
            new_col = self.cols
            self.cols += 1
            for y in range(self.rows):
                t = Tile(new_col, y, Tile.EMPTY)
                rr = random.random()
                if rr < 0.08:
                    t.state = Tile.ROCK
                elif rr < 0.20:
                    t.state = Tile.WEED
                self.tiles[(new_col, y)] = t
            return (True, cost)
        if self.rows < MAX_FARM_ROWS:
            new_row = self.rows
            self.rows += 1
            for x in range(self.cols):
                t = Tile(x, new_row, Tile.EMPTY)
                rr = random.random()
                if rr < 0.08:
                    t.state = Tile.ROCK
                elif rr < 0.20:
                    t.state = Tile.WEED
                self.tiles[(x, new_row)] = t
            return (True, cost)
        return (False, cost)

    # ---------- 时间事件 ----------
    def _on_hour_passed(self, tm, hour_int):
        gm = self.weather_mgr.growth_multiplier
        wc = self.weather_mgr.wither_chance_per_hour
        # 霜冻：对不耐寒作物额外损伤
        frost_extra = 0.03 if self.weather_mgr.is_frost() else 0.0
        for t in self.tiles.values():
            if not t.has_crop:
                continue
            c = t.crop
            need = c.data["water_need"]
            c.grow_hour(gm, max(t.water_level, c.water_received_today), need)
            # 枯萎判定
            if not c.is_dead:
                # 霜冻季节或作物不在季节里 → 加大概率
                season_mismatch = tm.season not in c.data["seasons"]
                extra = wc + frost_extra + (0.02 if season_mismatch else 0.0)
                c.try_wither(extra)

    def _on_day_passed(self, tm):
        # 自然浇水（雨天）
        self.apply_rain_watering()
        # 每格作物日结算
        for t in self.tiles.values():
            t.water_level = 0
            if t.has_crop:
                c = t.crop
                c.on_day_passed(c.data["water_need"])
                # 连续施肥计数每日清空（但仍在当日内）
                # 施肥 streak 不清，给玩家一个"每天都施肥3次也烧"的警告
        # 每天自动清一下死亡作物（可选，也可以让玩家自己清）

    def _on_season_passed(self, tm):
        # 换季：若作物不适应当前季节，让其缓慢枯萎（加快）
        for t in self.tiles.values():
            if t.has_crop and not t.crop.is_dead:
                if tm.season not in t.crop.data["seasons"]:
                    t.crop.health -= 40
                    if t.crop.health <= 0:
                        t.crop.is_withered = True

    # ---------- 序列化 ----------
    def to_dict(self):
        return {
            "cols": self.cols,
            "rows": self.rows,
            "tiles": [t.to_dict() for t in self.tiles.values()],
        }

    def load_dict(self, d):
        self.cols = d.get("cols", FARM_COLS)
        self.rows = d.get("rows", FARM_ROWS)
        self.tiles = {}
        for td in d.get("tiles", []):
            t = Tile.from_dict(td)
            self.tiles[(t.gx, t.gy)] = t

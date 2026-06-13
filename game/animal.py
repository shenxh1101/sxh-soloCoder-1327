import random
from game.constants import BUILDINGS, ANIMALS, ANIMAL_FEED_COST


class Animal:
    """一只动物的状态。"""

    def __init__(self, animal_id, name=None):
        self.animal_id = animal_id
        self.name = name or self._random_name()
        self.hunger = 100.0        # 0 饿晕，100 饱
        self.clean = 100.0         # 0 很脏，100 干净
        self.happiness = 100.0     # 综合心情
        self.produce_timer = 0     # 距离下一次产出还有几天
        self.is_sick = False

    def _random_name(self):
        return random.choice(["小黄", "花花", "嘟嘟", "豆豆", "阿毛", "滚滚", "咕咕", "哞哞", "游游"])

    @property
    def data(self):
        return ANIMALS[self.animal_id]

    # ---------- 产出条件 ----------
    def is_happy_enough(self):
        # 喂食>=50，清洁>=40 才能产出
        return self.hunger >= 45 and self.clean >= 35 and not self.is_sick

    # ---------- 喂食/清洁 ----------
    def feed(self, feed_amount=1):
        """喂 1 份饲料。返回饲料消耗份数。"""
        inc = 35 * feed_amount
        self.hunger = min(100.0, self.hunger + inc)
        return feed_amount

    def clean_animal(self):
        self.clean = 100.0

    # ---------- 每日结算 ----------
    def on_day_passed(self):
        data = self.data
        # 饿度下降
        self.hunger = max(0.0, self.hunger - data["hunger_degrade_per_day"])
        # 清洁下降
        self.clean = max(0.0, self.clean - data["clean_degrade_per_day"])
        # 心情
        self.happiness = (self.hunger * 0.5 + self.clean * 0.5)
        if self.hunger < 15 or self.clean < 20:
            self.is_sick = True
        elif self.hunger > 60 and self.clean > 60:
            self.is_sick = False
        # 产出计时
        if self.is_happy_enough():
            self.produce_timer += 1

    def can_produce(self):
        if not self.is_happy_enough():
            return False
        return self.produce_timer >= self.data["produce_days_interval"]

    def do_produce(self):
        if not self.can_produce():
            return None
        data = self.data
        lo, hi = data["products_per_time"]
        qty = random.randint(lo, hi)
        # 心情好加成产量
        if self.happiness > 80:
            qty += 1
        self.produce_timer = 0
        return (data["product"], qty)

    # ---------- 序列化 ----------
    def to_dict(self):
        return {
            "animal_id": self.animal_id,
            "name": self.name,
            "hunger": self.hunger,
            "clean": self.clean,
            "happiness": self.happiness,
            "produce_timer": self.produce_timer,
            "is_sick": self.is_sick,
        }

    @classmethod
    def from_dict(cls, d):
        inst = cls(d["animal_id"], d.get("name"))
        inst.hunger = d.get("hunger", 100.0)
        inst.clean = d.get("clean", 100.0)
        inst.happiness = d.get("happiness", 100.0)
        inst.produce_timer = d.get("produce_timer", 0)
        inst.is_sick = d.get("is_sick", False)
        return inst


class Building:
    """鸡舍/牛棚/鱼塘。"""

    def __init__(self, building_id, origin_gx, origin_gy):
        self.building_id = building_id
        self.origin_gx = origin_gx
        self.origin_gy = origin_gy
        self.animals = []      # list[Animal]

    @property
    def data(self):
        return BUILDINGS[self.building_id]

    @property
    def size(self):
        return self.data["size"]

    @property
    def name_cn(self):
        return self.data["cn_name"]

    @property
    def animal_kind_id(self):
        return self.data["animal"]

    def occupies(self, gx, gy):
        w, h = self.size
        return self.origin_gx <= gx < self.origin_gx + w and \
               self.origin_gy <= gy < self.origin_gy + h

    def add_animal(self, animal):
        if len(self.animals) >= self.data["max_animals"]:
            return False
        if animal.animal_id != self.animal_kind_id:
            return False
        self.animals.append(animal)
        return True

    def remove_animal(self, idx):
        if 0 <= idx < len(self.animals):
            return self.animals.pop(idx)
        return None

    # ---------- 批量操作 ----------
    def feed_all(self, feed_stock):
        """喂所有动物，消耗饲料，返回 (fed_count, consumed_feed)。"""
        fed = 0
        consumed = 0
        for a in self.animals:
            if a.hunger < 80 and feed_stock - consumed >= 1:
                used = a.feed(1)
                consumed += used
                fed += 1
        return (fed, consumed)

    def clean_all(self):
        cleaned = 0
        for a in self.animals:
            if a.clean < 90:
                a.clean_animal()
                cleaned += 1
        return cleaned

    def collect_products(self):
        """收集所有动物产出，返回 list[(product_id, qty)]。"""
        products = []
        for a in self.animals:
            p = a.do_produce()
            if p:
                products.append(p)
        return products

    def on_day_passed(self):
        for a in self.animals:
            a.on_day_passed()

    # ---------- 序列化 ----------
    def to_dict(self):
        return {
            "building_id": self.building_id,
            "origin_gx": self.origin_gx,
            "origin_gy": self.origin_gy,
            "animals": [a.to_dict() for a in self.animals],
        }

    @classmethod
    def from_dict(cls, d):
        inst = cls(d["building_id"], d["origin_gx"], d["origin_gy"])
        inst.animals = [Animal.from_dict(ad) for ad in d.get("animals", [])]
        return inst


class AnimalFarmManager:
    """管理建筑和动物。"""

    def __init__(self, time_mgr, farm):
        self.time_mgr = time_mgr
        self.farm = farm
        self.buildings = []
        time_mgr.on_day_passed(self._on_day_passed)

    # ---------- 建造 ----------
    def can_build_at(self, building_id, gx, gy):
        data = BUILDINGS.get(building_id)
        if not data:
            return False
        w, h = data["size"]
        for dy in range(h):
            for dx in range(w):
                tx, ty = gx + dx, gy + dy
                tile = self.farm.get_tile(tx, ty)
                if not tile or tile.occupant_building or tile.has_crop:
                    return False
        # 再看看不和已有建筑重叠
        for b in self.buildings:
            bw, bh = b.size
            if not (gx + w <= b.origin_gx or gx >= b.origin_gx + bw or
                    gy + h <= b.origin_gy or gy >= b.origin_gy + bh):
                return False
        return True

    def build(self, building_id, gx, gy, gold):
        """返回 (ok, cost)。"""
        data = BUILDINGS.get(building_id)
        if not data:
            return (False, 0)
        cost = data["build_cost"]
        if gold < cost:
            return (False, cost)
        if not self.can_build_at(building_id, gx, gy):
            return (False, cost)
        b = Building(building_id, gx, gy)
        self.buildings.append(b)
        # 标记这些 tile 被占用
        w, h = data["size"]
        for dy in range(h):
            for dx in range(w):
                t = self.farm.get_tile(gx + dx, gy + dy)
                if t:
                    t.occupant_building = building_id
        return (True, cost)

    def building_at(self, gx, gy):
        for b in self.buildings:
            if b.occupies(gx, gy):
                return b
        return None

    def buy_animal(self, building, gold, animal_feed_cost=ANIMAL_FEED_COST):
        """在某建筑里买一只动物。返回 (ok, cost, extra)。"""
        if not building:
            return (False, 0, None)
        data = ANIMALS[building.animal_kind_id]
        cost = data["buy_cost"]
        if gold < cost:
            return (False, cost, None)
        if len(building.animals) >= building.data["max_animals"]:
            return (False, cost, "full")
        a = Animal(building.animal_kind_id)
        building.add_animal(a)
        return (True, cost, a)

    # ---------- 整体结算 ----------
    def feed_all_buildings(self, feed_stock):
        """喂所有建筑的动物。返回 (总喂食数, 总消耗饲料)。"""
        total_fed = 0
        total_used = 0
        for b in self.buildings:
            f, u = b.feed_all(feed_stock - total_used)
            total_fed += f
            total_used += u
        return (total_fed, total_used)

    def clean_all_buildings(self):
        total = 0
        for b in self.buildings:
            total += b.clean_all()
        return total

    def collect_all_products(self):
        out = []
        for b in self.buildings:
            out.extend(b.collect_products())
        return out

    def _on_day_passed(self, tm):
        for b in self.buildings:
            b.on_day_passed()

    # ---------- 序列化 ----------
    def to_dict(self):
        return {
            "buildings": [b.to_dict() for b in self.buildings],
        }

    def load_dict(self, d):
        self.buildings = [Building.from_dict(bd) for bd in d.get("buildings", [])]
        # 重新在 tile 上标记占用
        for b in self.buildings:
            w, h = b.size
            for dy in range(h):
                for dx in range(w):
                    t = self.farm.get_tile(b.origin_gx + dx, b.origin_gy + dy)
                    if t:
                        t.occupant_building = b.building_id

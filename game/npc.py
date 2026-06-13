import random
from game.constants import (
    NPC_NAMES, QUEST_TEMPLATES, QUEST_DEADLINE_DAYS,
    NPC_MOVE_SPEED, SCREEN_WIDTH, SCREEN_HEIGHT, HUD_HEIGHT,
    SEASON_NAMES_CN
)


class Quest:
    """一个送货任务：把 X 个 item 送给某位村民。"""

    def __init__(self, giver_name, item_id, qty, reward_gold, deadline_day, deadline_season_idx, deadline_year):
        self.giver_name = giver_name
        self.item_id = item_id
        self.qty = qty
        self.reward_gold = reward_gold
        self.deadline_day = deadline_day
        self.deadline_season_idx = deadline_season_idx
        self.deadline_year = deadline_year
        self.completed = False
        self.accepted = False
        self.id = id(self)

    def is_overdue(self, time_mgr):
        if time_mgr.year > self.deadline_year:
            return True
        if time_mgr.year < self.deadline_year:
            return False
        if time_mgr.season_idx > self.deadline_season_idx:
            return True
        if time_mgr.season_idx < self.deadline_season_idx:
            return False
        return time_mgr.day > self.deadline_day

    def deadline_text(self):
        return f"{self.deadline_year}年 {SEASON_NAMES_CN[list(SEASON_NAMES_CN.keys())[self.deadline_season_idx]]} {self.deadline_day}日"

    def can_turn_in(self, inventory):
        return inventory.get(self.item_id, 0) >= self.qty

    def turn_in(self, inventory):
        """返回 True 表示任务成功。"""
        if not self.can_turn_in(inventory):
            return False
        inventory[self.item_id] -= self.qty
        if inventory[self.item_id] <= 0:
            del inventory[self.item_id]
        self.completed = True
        return True


class NPC:
    """一个在村子里随机走动的村民。"""

    def __init__(self, name, x, y, color=None):
        self.name = name
        self.x = float(x)
        self.y = float(y)
        self.color = color or (
            random.randint(80, 200),
            random.randint(80, 200),
            random.randint(80, 200),
        )
        # 移动
        self._target_x = self.x
        self._target_y = self.y
        self._rethink_timer = random.uniform(0.5, 2.0)
        # 任务
        self.available_quest = None
        # 简单的走动范围
        self.move_bounds = (24, HUD_HEIGHT + 24, SCREEN_WIDTH - 48, SCREEN_HEIGHT - 48)

    def pick_new_target(self):
        margin = 48
        self._target_x = random.uniform(margin, SCREEN_WIDTH - margin)
        self._target_y = random.uniform(HUD_HEIGHT + margin, SCREEN_HEIGHT - margin - 120)

    def update(self, dt, time_mgr):
        # 只有白天才走动
        if not time_mgr.is_day:
            return
        self._rethink_timer -= dt
        if self._rethink_timer <= 0:
            self.pick_new_target()
            self._rethink_timer = random.uniform(1.5, 4.0)
        # 向目标移动
        dx = self._target_x - self.x
        dy = self._target_y - self.y
        dist = (dx * dx + dy * dy) ** 0.5
        if dist > 2:
            nx = dx / dist
            ny = dy / dist
            self.x += nx * NPC_MOVE_SPEED * dt
            self.y += ny * NPC_MOVE_SPEED * dt

    def distance_to(self, px, py):
        return ((self.x - px) ** 2 + (self.y - py) ** 2) ** 0.5

    # ---------- 任务 ----------
    def try_generate_quest(self, time_mgr, item_name_func):
        """有概率生成一个新任务。"""
        if self.available_quest and (self.available_quest.accepted or self.available_quest.completed):
            self.available_quest = None
        if self.available_quest is not None:
            # 检查过期
            if self.available_quest.is_overdue(time_mgr):
                self.available_quest = None
            else:
                return
        if random.random() > 0.5:
            return
        tmpl = random.choice(QUEST_TEMPLATES)
        item_id, mn, mx, reward_mult = tmpl
        qty = random.randint(mn, mx)
        # 奖励 = 市价 × 数量 × 倍数 + 额外
        from game.constants import BASE_PRICES
        base = BASE_PRICES.get(item_id, 10)
        reward_gold = int(base * qty * reward_mult) + random.randint(10, 50)
        days = random.randint(*QUEST_DEADLINE_DAYS)
        # 计算截止日期
        d = time_mgr.day + days
        season_idx = time_mgr.season_idx
        year = time_mgr.year
        from game.constants import DAYS_PER_SEASON
        while d > DAYS_PER_SEASON:
            d -= DAYS_PER_SEASON
            season_idx += 1
            if season_idx >= 4:
                season_idx = 0
                year += 1
        q = Quest(self.name, item_id, qty, reward_gold, d, season_idx, year)
        self.available_quest = q


class NPCManager:
    """管理一群村民。"""

    def __init__(self, time_mgr, count=4):
        self.time_mgr = time_mgr
        self.npcs = []
        used_names = set()
        for i in range(count):
            while True:
                name = random.choice(NPC_NAMES)
                if name not in used_names:
                    used_names.add(name)
                    break
            x = random.randint(80, SCREEN_WIDTH - 80)
            y = random.randint(HUD_HEIGHT + 80, SCREEN_HEIGHT - 160)
            npc = NPC(name, x, y)
            npc.try_generate_quest(time_mgr, None)
            self.npcs.append(npc)
        time_mgr.on_day_passed(self._on_day_passed)

    def _on_day_passed(self, tm):
        for npc in self.npcs:
            npc.try_generate_quest(tm, None)
            # 清理过期已接任务？不，留给玩家自己决定

    def update(self, dt):
        for npc in self.npcs:
            npc.update(dt, self.time_mgr)

    def nearest_npc(self, px, py, max_dist=100):
        best = None
        bd = max_dist
        for npc in self.npcs:
            d = npc.distance_to(px, py)
            if d < bd:
                bd = d
                best = npc
        return best

    # ---------- 玩家接任务/交任务 -------------
    def interact_nearest(self, px, py, inventory, time_mgr, add_gold_func, log_func):
        npc = self.nearest_npc(px, py)
        if not npc:
            return
        q = npc.available_quest
        # 先检查玩家有没有可以交给这个 NPC 的已接受任务
        # 本实现里任务记在 NPC 上，未完成列表用 available_quest.accepted 状态
        # 所以先处理"交任务"
        if q and q.accepted and not q.completed:
            if q.is_overdue(time_mgr):
                log_func(f"[{npc.name}] 任务已过期，我再等等吧。")
                npc.available_quest = None
                npc.try_generate_quest(time_mgr, None)
                return
            if q.can_turn_in(inventory):
                q.turn_in(inventory)
                add_gold_func(q.reward_gold)
                log_func(f"[{npc.name}] 任务完成！奖励 {q.reward_gold} 金币，谢谢你！")
                npc.available_quest = None
                npc.try_generate_quest(time_mgr, None)
                return
            else:
                log_func(f"[{npc.name}] 还差一些 {_item_cn(q.item_id)}，请继续准备。")
                return
        # 再接任务
        if q and not q.accepted and not q.completed:
            if q.is_overdue(time_mgr):
                npc.available_quest = None
                npc.try_generate_quest(time_mgr, None)
                return
            q.accepted = True
            log_func(f"[{npc.name}] 接下任务：送 {q.qty} 个 {_item_cn(q.item_id)}，截止 {q.deadline_text()}，奖励 {q.reward_gold} 金。")
            return
        # 没任务就打招呼
        greetings = [
            f"[{npc.name}] 你好呀，农场主！",
            f"[{npc.name}] 今天天气真{_weather_word(time_mgr)}呢~",
            f"[{npc.name}] 今年收成一定不错！",
            f"[{npc.name}] 有事尽管找我。",
        ]
        log_func(random.choice(greetings))

    def list_active_quests(self):
        result = []
        for npc in self.npcs:
            q = npc.available_quest
            if q and q.accepted and not q.completed:
                result.append((npc.name, q))
        return result

    # ---------- 序列化 ----------
    def to_dict(self):
        npcs = []
        for npc in self.npcs:
            q = None
            if npc.available_quest:
                qa = npc.available_quest
                q = {
                    "giver_name": qa.giver_name,
                    "item_id": qa.item_id,
                    "qty": qa.qty,
                    "reward_gold": qa.reward_gold,
                    "deadline_day": qa.deadline_day,
                    "deadline_season_idx": qa.deadline_season_idx,
                    "deadline_year": qa.deadline_year,
                    "completed": qa.completed,
                    "accepted": qa.accepted,
                }
            npcs.append({
                "name": npc.name,
                "x": npc.x,
                "y": npc.y,
                "color": list(npc.color),
                "available_quest": q,
            })
        return {"npcs": npcs}

    def load_dict(self, d):
        self.npcs = []
        for nd in d.get("npcs", []):
            npc = NPC(nd["name"], nd["x"], nd["y"], tuple(nd["color"]))
            q = nd.get("available_quest")
            if q:
                qa = Quest(
                    q["giver_name"], q["item_id"], q["qty"], q["reward_gold"],
                    q["deadline_day"], q["deadline_season_idx"], q["deadline_year"]
                )
                qa.accepted = q.get("accepted", False)
                qa.completed = q.get("completed", False)
                npc.available_quest = qa
            self.npcs.append(npc)


# ---------- 辅助 ----------
def _item_cn(item_id):
    from game.market import _item_cn_name
    return _item_cn_name(item_id)


def _weather_word(time_mgr):
    # 这里不依赖 weather，用季节猜一下
    return time_mgr.season_name_cn

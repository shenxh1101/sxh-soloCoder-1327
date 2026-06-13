import random

# ==================== 屏幕配置 ====================
TILE_SIZE = 48
SCREEN_WIDTH = 960
SCREEN_HEIGHT = 640
FPS = 60

# ==================== 地图配置 ====================
FARM_COLS = 10
FARM_ROWS = 8
FARM_START_X = 24
FARM_START_Y = 96
FARM_TILE = TILE_SIZE

# 可扩展的最大农田
MAX_FARM_COLS = 14
MAX_FARM_ROWS = 10

# 扩地价格（每次扩展一行/列的基础价）
EXPAND_COST = 500

# ==================== 颜色定义 ====================
COLOR_BG_NIGHT = (20, 20, 50)
COLOR_BG_DAY = (135, 206, 235)
COLOR_GRASS = (76, 175, 80)
COLOR_SOIL_DIRT = (139, 90, 43)
COLOR_SOIL_TILLED = (110, 72, 38)
COLOR_SOIL_WET = (75, 50, 25)
COLOR_SOIL_DRY = (160, 120, 80)
COLOR_WOOD = (121, 85, 72)
COLOR_WATER = (41, 128, 185)
COLOR_STONE = (127, 140, 141)
COLOR_TEXT = (40, 40, 40)
COLOR_TEXT_LIGHT = (240, 240, 240)
COLOR_UI_BG = (245, 241, 225)
COLOR_UI_BORDER = (101, 67, 33)
COLOR_GOLD = (255, 215, 0)
COLOR_BUTTON = (230, 215, 180)
COLOR_BUTTON_HOVER = (200, 180, 140)
COLOR_WARNING = (231, 76, 60)
COLOR_SUCCESS = (39, 174, 96)

# ==================== 季节定义 ====================
SEASONS = ["spring", "summer", "autumn", "winter"]
SEASON_NAMES_CN = {"spring": "春", "summer": "夏", "autumn": "秋", "winter": "冬"}
SEASON_COLORS = {
    "spring": (180, 240, 180),
    "summer": (135, 206, 235),
    "autumn": (240, 180, 80),
    "winter": (200, 220, 240),
}
DAYS_PER_SEASON = 10

# ==================== 时间配置 ====================
# 1 游戏日 = 多少真实秒（可通过睡眠加速）
DAY_DURATION_SEC = 120
# 白天开始/结束小时
DAY_START_HOUR = 6
NIGHT_START_HOUR = 20

# ==================== 天气定义 ====================
WEATHERS = ["sunny", "rainy", "drought", "frost"]
WEATHER_NAMES_CN = {
    "sunny": "晴天",
    "rainy": "雨天",
    "drought": "干旱",
    "frost": "霜冻",
}

# 天气对作物生长速度的乘数
WEATHER_GROWTH_MULTIPLIER = {
    "sunny": 1.0,
    "rainy": 1.2,
    "drought": 0.4,
    "frost": 0.2,
}

# 天气对作物枯萎概率（每小时）
WEATHER_WITHER_CHANCE = {
    "sunny": 0.0,
    "rainy": 0.0,
    "drought": 0.02,
    "frost": 0.03,
}

# 天气对每日自然浇水水量
WEATHER_WATER_AMOUNT = {
    "sunny": 0,
    "rainy": 2,
    "drought": 0,
    "frost": 0,
}

# 不同季节天气概率
SEASON_WEATHER_PROBS = {
    "spring": {"sunny": 0.45, "rainy": 0.45, "drought": 0.05, "frost": 0.05},
    "summer": {"sunny": 0.35, "rainy": 0.25, "drought": 0.40, "frost": 0.00},
    "autumn": {"sunny": 0.50, "rainy": 0.30, "drought": 0.10, "frost": 0.10},
    "winter": {"sunny": 0.30, "rainy": 0.20, "drought": 0.10, "frost": 0.40},
}

def pick_weather_for_season(season):
    probs = SEASON_WEATHER_PROBS[season]
    r = random.random()
    acc = 0.0
    for w, p in probs.items():
        acc += p
        if r <= acc:
            return w
    return "sunny"

# ==================== 作物定义（8种） ====================
CROPS = {
    "wheat": {
        "name": "小麦",
        "cn_name": "小麦",
        "seed_cost": 10,
        "base_sell": 25,
        "growth_days": 3,
        "stages": 4,
        "seasons": ["spring", "autumn"],
        "water_need": 1,          # 每天需要的浇水次数
        "fertilizer_benefit": 1.3,  # 施肥生长加成
        "max_harvests": 1,        # 只能收获一次
        "color_seed": (180, 180, 120),
        "color_sprout": (130, 180, 90),
        "color_grow": (100, 170, 60),
        "color_mature": (210, 180, 60),
    },
    "corn": {
        "name": "玉米",
        "cn_name": "玉米",
        "seed_cost": 20,
        "base_sell": 60,
        "growth_days": 5,
        "stages": 4,
        "seasons": ["spring", "summer"],
        "water_need": 2,
        "fertilizer_benefit": 1.4,
        "max_harvests": 1,
        "color_seed": (230, 200, 80),
        "color_sprout": (140, 190, 80),
        "color_grow": (70, 150, 50),
        "color_mature": (240, 210, 60),
    },
    "pumpkin": {
        "name": "南瓜",
        "cn_name": "南瓜",
        "seed_cost": 35,
        "base_sell": 120,
        "growth_days": 7,
        "stages": 5,
        "seasons": ["autumn"],
        "water_need": 2,
        "fertilizer_benefit": 1.5,
        "max_harvests": 1,
        "color_seed": (180, 130, 60),
        "color_sprout": (130, 180, 80),
        "color_grow": (80, 150, 50),
        "color_mature": (230, 120, 40),
    },
    "tomato": {
        "name": "番茄",
        "cn_name": "番茄",
        "seed_cost": 25,
        "base_sell": 70,
        "growth_days": 5,
        "stages": 4,
        "seasons": ["summer"],
        "water_need": 2,
        "fertilizer_benefit": 1.4,
        "max_harvests": 3,  # 多次收获
        "reharvest_days": 2,
        "color_seed": (220, 180, 120),
        "color_sprout": (130, 180, 90),
        "color_grow": (80, 150, 60),
        "color_mature": (230, 60, 60),
    },
    "strawberry": {
        "name": "草莓",
        "cn_name": "草莓",
        "seed_cost": 40,
        "base_sell": 90,
        "growth_days": 6,
        "stages": 4,
        "seasons": ["spring"],
        "water_need": 2,
        "fertilizer_benefit": 1.4,
        "max_harvests": 4,
        "reharvest_days": 2,
        "color_seed": (210, 150, 150),
        "color_sprout": (150, 200, 100),
        "color_grow": (90, 160, 70),
        "color_mature": (230, 70, 90),
    },
    "rice": {
        "name": "水稻",
        "cn_name": "水稻",
        "seed_cost": 15,
        "base_sell": 45,
        "growth_days": 4,
        "stages": 4,
        "seasons": ["summer", "autumn"],
        "water_need": 3,  # 水稻需要大量水
        "fertilizer_benefit": 1.3,
        "max_harvests": 1,
        "color_seed": (220, 210, 160),
        "color_sprout": (140, 180, 120),
        "color_grow": (100, 160, 90),
        "color_mature": (240, 220, 120),
    },
    "cabbage": {
        "name": "白菜",
        "cn_name": "白菜",
        "seed_cost": 12,
        "base_sell": 35,
        "growth_days": 3,
        "stages": 4,
        "seasons": ["spring", "autumn", "winter"],
        "water_need": 1,
        "fertilizer_benefit": 1.2,
        "max_harvests": 1,
        "color_seed": (180, 190, 170),
        "color_sprout": (160, 200, 130),
        "color_grow": (110, 180, 110),
        "color_mature": (180, 230, 170),
    },
    "blueberry": {
        "name": "蓝莓",
        "cn_name": "蓝莓",
        "seed_cost": 50,
        "base_sell": 140,
        "growth_days": 8,
        "stages": 5,
        "seasons": ["summer", "autumn"],
        "water_need": 2,
        "fertilizer_benefit": 1.5,
        "max_harvests": 3,
        "reharvest_days": 3,
        "color_seed": (150, 130, 190),
        "color_sprout": (140, 170, 120),
        "color_grow": (80, 140, 90),
        "color_mature": (90, 80, 180),
    },
}

def get_available_crops(season):
    return [cid for cid, data in CROPS.items() if season in data["seasons"]]

# ==================== 工具定义 ====================
TOOLS = {
    "hoe": {
        "name": "锄头",
        "cn_name": "锄头",
        "action": "till",
        "levels": [
            {"level": 1, "upgrade_cost": 0,   "range": 1, "efficiency": 1.0, "desc": "开垦 1 格土地"},
            {"level": 2, "upgrade_cost": 300, "range": 1, "efficiency": 1.3, "desc": "开垦效率 +30%"},
            {"level": 3, "upgrade_cost": 800, "range": 2, "efficiency": 1.5, "desc": "可横向开垦 2 格"},
            {"level": 4, "upgrade_cost": 2000,"range": 3, "efficiency": 2.0, "desc": "可横向开垦 3 格"},
        ],
    },
    "water_can": {
        "name": "水壶",
        "cn_name": "水壶",
        "action": "water",
        "levels": [
            {"level": 1, "upgrade_cost": 0,    "capacity": 10, "water_per_use": 1, "range": 1, "desc": "容量 10，每次浇 1 格"},
            {"level": 2, "upgrade_cost": 400,  "capacity": 20, "water_per_use": 1, "range": 1, "desc": "容量 20"},
            {"level": 3, "upgrade_cost": 1000, "capacity": 30, "water_per_use": 1, "range": 3, "desc": "容量 30，范围 3 格"},
            {"level": 4, "upgrade_cost": 2500, "capacity": 50, "water_per_use": 2, "range": 3, "desc": "容量 50，每次 2 水量"},
        ],
    },
    "sickle": {
        "name": "镰刀",
        "cn_name": "镰刀",
        "action": "harvest",
        "levels": [
            {"level": 1, "upgrade_cost": 0,    "range": 1, "bonus": 0.0, "desc": "收割 1 格"},
            {"level": 2, "upgrade_cost": 350,  "range": 1, "bonus": 0.1, "desc": "售价 +10%"},
            {"level": 3, "upgrade_cost": 900,  "range": 2, "bonus": 0.2, "desc": "范围 2 格，售价 +20%"},
            {"level": 4, "upgrade_cost": 2200, "range": 3, "bonus": 0.35,"desc": "范围 3 格，售价 +35%"},
        ],
    },
    "axe": {
        "name": "斧头",
        "cn_name": "斧头",
        "action": "chop",
        "levels": [
            {"level": 1, "upgrade_cost": 0,    "power": 1,  "desc": "清理杂草/石块"},
            {"level": 2, "upgrade_cost": 250,  "power": 2,  "desc": "更快清理"},
            {"level": 3, "upgrade_cost": 700,  "power": 3,  "desc": "高效清理"},
            {"level": 4, "upgrade_cost": 1800, "power": 4,  "desc": "清理大师"},
        ],
    },
}

# 每格肥料购买价
FERTILIZER_COST = 15
FERTILIZER_APPLY_BURN_STREAK = 3  # 连续施肥多少次开始烧苗

# ==================== 动物/建筑定义 ====================
BUILDINGS = {
    "chicken_coop": {
        "name": "鸡舍",
        "cn_name": "鸡舍",
        "build_cost": 800,
        "size": (2, 2),
        "max_animals": 6,
        "animal": "chicken",
        "color": (210, 160, 90),
        "roof_color": (180, 80, 60),
    },
    "cow_barn": {
        "name": "牛棚",
        "cn_name": "牛棚",
        "build_cost": 2000,
        "size": (3, 2),
        "max_animals": 4,
        "animal": "cow",
        "color": (160, 110, 70),
        "roof_color": (100, 60, 40),
    },
    "fish_pond": {
        "name": "鱼塘",
        "cn_name": "鱼塘",
        "build_cost": 1200,
        "size": (3, 3),
        "max_animals": 8,
        "animal": "fish",
        "color": (60, 130, 190),
        "roof_color": (40, 100, 160),
    },
}

ANIMALS = {
    "chicken": {
        "name": "鸡",
        "cn_name": "鸡",
        "buy_cost": 150,
        "feed_cost_per_day": 2,
        "product": "egg",
        "product_name": "鸡蛋",
        "product_base_sell": 20,
        "produce_days_interval": 1,
        "products_per_time": (1, 2),  # 随机产量
        "clean_degrade_per_day": 15,  # 每天清洁度下降
        "hunger_degrade_per_day": 25,
        "color": (250, 230, 180),
    },
    "cow": {
        "name": "牛",
        "cn_name": "牛",
        "buy_cost": 800,
        "feed_cost_per_day": 8,
        "product": "milk",
        "product_name": "牛奶",
        "product_base_sell": 80,
        "produce_days_interval": 1,
        "products_per_time": (2, 4),
        "clean_degrade_per_day": 12,
        "hunger_degrade_per_day": 20,
        "color": (180, 150, 120),
    },
    "fish": {
        "name": "鱼",
        "cn_name": "鱼",
        "buy_cost": 120,
        "feed_cost_per_day": 3,
        "product": "fish_meat",
        "product_name": "鱼获",
        "product_base_sell": 50,
        "produce_days_interval": 2,
        "products_per_time": (1, 3),
        "clean_degrade_per_day": 10,
        "hunger_degrade_per_day": 18,
        "color": (120, 180, 220),
    },
}

# 动物饲料购买价
ANIMAL_FEED_COST = 5

# ==================== 物品基础价格（用于市场） ====================
BASE_PRICES = {}
for cid, data in CROPS.items():
    BASE_PRICES[cid] = data["base_sell"]
for aid, data in ANIMALS.items():
    BASE_PRICES[data["product"]] = data["product_base_sell"]

# 市场价格每日波动范围
MARKET_FLUCT_MIN = 0.7
MARKET_FLUCT_MAX = 1.5

# ==================== NPC 定义 ====================
NPC_NAMES = [
    "老王", "李婶", "张三", "陈妹", "赵伯", "孙七", "周姐", "吴大爷"
]

# 任务：把某种物品送给某个人
QUEST_TEMPLATES = [
    # (item_id, min_count, max_count, reward_multiplier)
    ("wheat", 3, 8, 1.8),
    ("corn", 2, 5, 1.9),
    ("tomato", 2, 6, 1.7),
    ("pumpkin", 1, 3, 2.0),
    ("strawberry", 2, 5, 2.0),
    ("cabbage", 3, 8, 1.6),
    ("rice", 3, 7, 1.8),
    ("blueberry", 2, 4, 2.2),
    ("egg", 3, 10, 1.7),
    ("milk", 2, 5, 1.9),
    ("fish_meat", 2, 6, 1.8),
]

QUEST_DEADLINE_DAYS = (2, 4)

# NPC 速度
NPC_MOVE_SPEED = 60  # 像素/秒

# ==================== UI 布局 ====================
HUD_HEIGHT = 96
INVENTORY_COLS = 8
INVENTORY_ROWS = 4
INVENTORY_SLOT_SIZE = 56

# ==================== 玩家初始数据 ====================
START_GOLD = 500
START_INVENTORY = {
    "wheat_seed": 5,
    "cabbage_seed": 5,
}
START_TOOLS_LEVEL = {
    "hoe": 1,
    "water_can": 1,
    "sickle": 1,
    "axe": 1,
}

# 玩家移动速度
PLAYER_SPEED = 180

# ==================== 存档文件名 ====================
SAVE_FILE = "farm_save.json"

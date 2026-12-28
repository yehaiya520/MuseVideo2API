"""Short original scene studies, composed locally without media inputs."""
from contextlib import closing
from hashlib import sha256
from pathlib import Path
from secrets import choice
import sqlite3
from typing import Literal

from fastapi import Depends, HTTPException

# Each subject has two independent beats and a finishing detail.
SCENES = [
    ("水乡", "薄雾低过石桥", "一支木桨揉碎满河灯火", "乌篷船从桥影里划出半轮月亮", "水纹里的碎金"),
    ("公路", "盐湖尽头，天与地只隔一线", "摩托车拖着长影向云层深处驶去", "一辆旧车掠过浅水，身后升起两翼白浪", "地平线上的微光"),
    ("舞台", "空剧场只亮一束灯", "舞者旋身，长袖在暗处写下一个圆", "足尖点地，裙摆抖落一圈细尘", "舞鞋的缎面"),
    ("太空", "舷窗外，蓝色星球刚刚破晓", "一滴水悬在失重的船舱，兜住整片黎明", "宇航员摘下手套，指尖触到日出的倒影", "舷窗边的薄光"),
    ("手艺", "陶房里斜斜落进一束晨光", "湿泥在掌心缓缓立起，收成细颈", "指腹轻压杯沿，转出一圈细浪", "陶土上的指纹"),
    ("自然", "初雪压低了松枝", "赤狐纵身越过小溪，惊落一树细雪", "一头幼鹿从枝下探出鼻尖，呵出一团白雾", "枝头透亮的冰晶"),
    ("奇幻", "午夜的城漂在云海上", "一尾巨鲸从塔尖游过，满城的灯随之明灭", "送信的小飞艇擦过钟楼，惊起一群纸鸟", "云层的银边"),
    ("市井", "天刚蒙亮，街角的早点铺开了门", "竹盖揭开，白汽把师傅的笑脸藏了一瞬", "第一笼包子端上木桌，热气绕过一双小手", "蒸笼上的水珠"),
    ("微距", "雨停在一片荷叶上", "蜻蜓轻点叶尖，水珠滚成一颗圆月", "一只小甲虫顶着露珠，翻过叶脉的山脊", "露珠里的倒影"),
    ("悬疑", "末班电车空无一人", "隧道的灯逐格掠过，一把湿伞慢慢倾倒", "车门在黑暗中打开，一张车票贴地滑来", "玻璃上的雨痕"),
    ("运动", "海风把浪尖吹成了白雾", "冲浪者压低重心，在浪壁上划出一道弧", "冲浪板破浪腾起，水花在身后开成扇面", "逆光中的水沫"),
    ("静物", "午后，窗棂在桌上投下斜格", "一颗青梅落进玻璃杯，气泡纷纷浮起", "冰块轻碰杯壁，光斑游过摊开的信纸", "杯沿的折光"),
    ("武侠", "竹林深处，雨声骤密", "剑客收剑入鞘，一片竹叶才落到肩头", "白衣人踏过浅溪，斗笠边飞出一线雨珠", "湿竹的光泽"),
    ("童话", "小镇睡在一只玻璃球里", "小熊点亮路灯，雪花才开始飘", "戴围巾的兔子推开窗，放走一颗星星", "屋檐下的灯影"),
    ("建筑", "午后的光穿过拱廊", "一辆单车穿行明暗，影子被石柱切成短句", "白鸽从台阶上飞起，羽影沿高墙掠过", "石墙的斑驳肌理"),
    ("深海", "海沟深处没有月亮", "一群水母次第发亮，托起一片倒悬的星空", "魔鬼鱼舒展双翼，身后浮游生物泛起微光", "水中细碎的光点"),
    ("肖像", "窗边的人正读一封旧信", "风翻起纸角，嘴角也微微扬起", "目光从字里行间移向窗外，眼里亮了一瞬", "睫毛下的细影"),
    ("探险", "沙丘尽头只剩一线夕照", "旅人牵着骆驼翻过沙脊，长影先一步抵达谷底", "一列驼队沉入坡后，风正抹平最后的脚印", "风刻的沙纹"),
    ("机械", "旧钟的背板缓缓打开", "游丝一收一放，齿轮咬住了下一秒", "小小的铜鸟探出身子，翅膀轻颤两下", "齿尖的磨痕"),
    ("节庆", "长街入夜，檐下挂满鱼灯", "孩子举灯跑过，整条街像河水一样亮起来", "提灯的人群转过街角，一尾尾游鱼跃上墙头", "灯纸的纤维"),
    ("田园", "麦田一直铺到远山", "女孩提着草帽跑过田埂，风从她身后赶来", "一只黄狗跃出麦浪，又一头扎进夏天", "麦芒上的日光"),
    ("音乐", "排练室里只剩最后一位琴手", "琴弓轻轻离弦，松香粉还悬在光里", "指尖揉动琴弦，窗纱跟着呼吸", "琴身的木纹"),
    ("都市", "雨夜的天台高过霓虹", "晾衣绳上的白衬衣被风鼓起，像一张远航的帆", "一只猫踩过积水，脚下的城市晃了晃", "积水里的灯火"),
    ("纸艺", "一本立体书在桌上展开", "纸山层层立起，小火车钻出折痕里的隧道", "折纸帆船顺着书脊远去，书页拱成海浪", "纸边的细小毛刺"),
]

LOOKS = (
    "水墨淡彩，留几分纸白", "复古胶片，暗部带细颗粒", "日系水彩，边缘轻轻洇开",
    "写实摄影，光比柔和", "木刻版画，明暗分得干净", "油画厚涂，笔触顺着光走",
    "粉彩插画，轮廓柔软", "赛璐璐动画，色块清透", "丝网印刷，套色略有错位",
    "工笔设色，细线勾出层次", "黏土定格，保留手捏的痕迹", "梦幻柔焦，高光泛起薄雾",
    "彩铅手绘，线条疏密有致", "电影质感，冷暖光交错", "平面剪纸，层层叠出景深",
    "印象派油彩，碎笔铺光",
)
CAMERA = (
    "镜头缓推", "横移半步", "固定机位", "镜头缓缓拉远", "低机位轻推",
    "镜头徐徐升起", "小幅弧线绕拍", "长焦静观",
)
FRAME = ("三分构图", "低视点取景", "斜线构图", "前景虚化", "偏心构图", "纵深构图", "居中取景", "边缘留白")


def compose(scene, look, kind):
    _, opening, a, b, detail = scene
    action = choice((a, b))
    lens = choice(CAMERA if kind == "video" else FRAME)
    finish = choice(("突出", "细描", "让视线落在", "保留")) + detail
    return choice((
        f"{opening}，{action}。{lens}，{finish}。{look}。",
        f"{look}。{opening}。{lens}，{action}，{finish}。",
        f"{lens}，{opening}。{action}。{look}，{finish}。",
        f"{opening}。{action}。{finish}，{lens}。{look}。",
    ))


def random_scene(path, kind):
    with closing(sqlite3.connect(path, timeout=5)) as db, db:
        db.execute("CREATE TABLE IF NOT EXISTS samples (digest BLOB PRIMARY KEY, topic TEXT, look TEXT)")
        db.execute("BEGIN IMMEDIATE")
        recent = db.execute("SELECT topic, look FROM samples ORDER BY rowid DESC LIMIT 16").fetchall()
        topics = {row[0] for row in recent}
        looks = {row[1] for row in recent[:10]}
        scenes = [s for s in SCENES if s[0] not in topics]
        styles = [s for s in LOOKS if s not in looks]
        for _ in range(128):
            scene, look = choice(scenes), choice(styles)
            line = compose(scene, look, kind)
            digest = sha256(line.encode()).digest()
            if db.execute("INSERT OR IGNORE INTO samples VALUES (?,?,?)", (digest, scene[0], look)).rowcount:
                return line
    raise HTTPException(409, "暂时没有新示例，请稍后再试。")


def attach(app, auth, state):
    @app.post("/studio-prompt", include_in_schema=False)
    def suggest(kind: Literal["video", "image"], _=Depends(auth)):
        return {"prompt": random_scene(Path(state) / "ideas.sqlite3", kind)}

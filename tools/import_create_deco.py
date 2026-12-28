"""Brings all blocks, items, textures, models, recipes, loot tables, tags, CTM, and texts of
Create Deco (talrey, CC0, 1.21-neo commit 0863b77) into the standalone horizon-create-deco mod.
Usage: python tools/import_create_deco.py ../../Create-Deco-source"""
import json, os, shutil, sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "create-rustified-shared", "tools")))
import gen_ctm

SRC, NS = sys.argv[1], "createdeco"
RES = f"{SRC}/src/main/resources"
LANG, TAGS, TABS = {}, {}, {"props": [], "bricks": []}


def load(p):
    with open(p, encoding="utf8") as f: return json.load(f)


def write(p, j):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf8", newline="\n") as f: json.dump(j, f, indent=2, ensure_ascii=False); f.write("\n")


def full(name): return name if ":" in name else f"{NS}:{name}"
def short(name): return name.split(":")[-1].split("/")[-1]
def tag(path, name): TAGS.setdefault(path, []).append(name if name.startswith("#") else full(name))
def model(name, parent, **textures): write(f"assets/{NS}/models/{name}.json", {"parent": parent, "textures": textures})


def picture(rel):
    to = f"assets/{NS}/textures/{rel}.png"
    src = f"{RES}/{to}"
    if not os.path.exists(src):
        raise FileNotFoundError(f"Missing texture: {src}")
    os.makedirs(os.path.dirname(to), exist_ok=True)
    shutil.copyfile(src, to)


def item_model(name, at): write(f"assets/{NS}/items/{name}.json", {"model": {"type": "minecraft:model", "model": f"{NS}:{at}"}})


def recipe(name, j, category=None, needs=None):
    write(f"data/{NS}/recipe/{name}.json", j)
    if not needs: return
    write(f"data/{NS}/advancement/recipes/{category}/{name}.json", {
        "parent": "minecraft:recipes/root",
        "criteria": {"has_item": {"conditions": {"items": [{"items": needs}]}, "trigger": "minecraft:inventory_changed"},
                     "has_the_recipe": {"conditions": {"recipes": full(name)}, "trigger": "minecraft:recipe_unlocked"}},
        "requirements": [["has_the_recipe", "has_item"]], "rewards": {"recipes": [full(name)]}})


def shaped(name, out, count, pattern, key, needs, category="building_blocks", group=None):
    j = {"type": "minecraft:crafting_shaped", "category": "building" if category == "building_blocks" else "misc"}
    if group: j["group"] = group
    recipe(name, j | {"key": key, "pattern": pattern, "result": {"count": count, "id": full(out)}}, category, needs)


def shapeless(name, out, count, parts, needs, category="building_blocks", group=None):
    j = {"type": "minecraft:crafting_shapeless", "category": "building" if category == "building_blocks" else "misc",
         "ingredients": parts, "result": {"count": count, "id": full(out)}}
    if group: j["group"] = group
    recipe(name, j, category, needs)


def stonecutting(out, sources):
    for n in sorted({n for _, n in sources}):
        of = [full(s) for s, m in sources if m == n]
        recipe(f"{out}_stonecutting" + (f"_{n}" if n > 1 else ""),
               {"type": "minecraft:stonecutting", "ingredient": of if len(of) > 1 else of[0], "result": {"count": n, "id": full(out)}})


def drops(name, double=False, only=None, custom_pools=None):
    if custom_pools is not None:
        write(f"data/{NS}/loot_table/blocks/{name}.json", {"type": "minecraft:block", "pools": custom_pools})
        return
    entry = {"type": "minecraft:item", "name": full(name)}
    if double:
        entry["modifier"] = {"type": "minecraft:set_count", "count": 2.0,
                             "condition": {"type": "minecraft:match_block", "blocks": full(name), "state": {"type": "double"}}}
        pool = {"rolls": 1.0, "entries": [entry]}
    else: pool = {"rolls": 1.0, "entries": [entry], "condition": only or {"type": "minecraft:survives_explosion"}}
    write(f"data/{NS}/loot_table/blocks/{name}.json", {"type": "minecraft:block", "pools": [pool]})


def block(name, title, template, tab, double=False, only=None, pickaxe=True, custom_pools=None, **more):
    write(f"data/{NS}/horizon/block/{name}.json", {"template": template, **more})
    drops(name, double, only, custom_pools)
    LANG[f"block.{NS}.{name}"] = title
    if tab: TABS[tab].append(full(name))
    if pickaxe: tag("minecraft/tags/block/mineable/pickaxe", name)


def states(name, j): write(f"assets/{NS}/blockstates/{name}.json", j)


def apply(at, x=0, y=0, lock=False):
    j = {"model": f"{NS}:block/{at}" if ":" not in at else at}
    if x: j["x"] = x
    if y: j["y"] = y
    if lock: j["uvlock"] = True
    return j


def rot_box_cw_y(b, times):
    x0, y0, z0, x1, y1, z1 = b
    for _ in range(times % 4):
        x0, z0, x1, z1 = 1.0 - z1, x0, 1.0 - z0, x1
    return [x0, y0, z0, x1, y1, z1]


def px(x0, y0, z0, x1, y1, z1):
    return [x0 / 16.0, y0 / 16.0, z0 / 16.0, x1 / 16.0, y1 / 16.0, z1 / 16.0]


YROT = {"south": 0, "west": 90, "north": 180, "east": 270}
DYE_COLORS = [
    "white", "orange", "magenta", "light_blue", "yellow", "lime", "pink", "gray",
    "light_gray", "cyan", "purple", "blue", "brown", "green", "red", "black",
]


def nice(s):
    return " ".join(w.capitalize() for w in s.split("_"))


def stairs(name, texture):
    faces = dict(bottom=texture, side=texture, top=texture)
    for end in ("", "_inner", "_outer"):
        model(f"block/{name}{end}", f"minecraft:block/{end[1:] + '_' if end else ''}stairs", **faces)
    v = {}
    for facing, yaw in YROT.items():
        for half in ("bottom", "top"):
            for shape in ("straight", "inner_left", "inner_right", "outer_left", "outer_right"):
                y = yaw + 90
                if shape.endswith("left"): y += 270
                if shape != "straight" and half == "top": y += 90
                y %= 360
                v[f"facing={facing},half={half},shape={shape}"] = apply(
                    name + ("" if shape == "straight" else "_" + shape.split("_")[0]), 180 if half == "top" else 0, y, y != 0 or half == "top")
    states(name, {"variants": v})
    item_model(name, f"block/{name}")


def slab(name, whole, texture):
    faces = dict(bottom=texture, side=texture, top=texture)
    model(f"block/{name}", "minecraft:block/slab", **faces)
    model(f"block/{name}_top", "minecraft:block/slab_top", **faces)
    states(name, {"variants": {"type=bottom": apply(name), "type=top": apply(name + "_top"), "type=double": apply(whole)}})
    item_model(name, f"block/{name}")


def wall(name, texture):
    for end, parent in (("post", "template_wall_post"), ("side", "template_wall_side"), ("side_tall", "template_wall_side_tall")):
        model(f"block/{name}_{end}", f"minecraft:block/{parent}", wall=texture)
    model(f"item/{name}", "minecraft:block/wall_inventory", wall=texture)
    parts = [{"when": {"up": "true"}, "apply": apply(name + "_post")}]
    for side, y in (("east", 90), ("north", 0), ("south", 180), ("west", 270)):
        for height, end in (("low", "side"), ("tall", "side_tall")):
            parts.append({"when": {side: height}, "apply": apply(f"{name}_{end}", 0, y, True)})
    states(name, {"multipart": parts})
    item_model(name, f"item/{name}")


STONES = {"red": None, "scarlet": "crimsite", "dean": "ochrum", "verdant": "veridium", "blue": "asurine", "umber": "scoria", "pearl": "limestone", "dusk": "scorchia"}
TYPES = ("", "short", "tiled", "long", "corner", "cracked", "mossy")


def bricks(color):
    def named(kind, end): return f"{kind}_{color}_{end}" if kind else f"{color}_{end}"
    def whole(kind): return "minecraft:bricks" if color == "red" and not kind else named(kind, "bricks")
    plain = whole("")
    for kind in TYPES:
        if color == "red" and not kind: continue
        name, base = named(kind, "bricks"), named(kind, "brick")
        title = " ".join(w.capitalize() for w in (kind, color) if w)
        texture = f"block/palettes/bricks/{color}/{name}"
        picture(texture)
        texture = full(texture)
        model(f"block/{name}", "minecraft:block/cube_all", all=texture)
        states(name, {"variants": {"": apply(name)}})
        item_model(name, f"block/{name}")
        block(name, f"{title} Bricks", "minecraft:bricks", "bricks")
        stairs(f"{base}_stairs", texture)
        block(f"{base}_stairs", f"{title} Brick Stairs", "minecraft:brick_stairs", "bricks")
        slab(f"{base}_slab", name, texture)
        block(f"{base}_slab", f"{title} Brick Slab", "minecraft:brick_slab", "bricks", double=True)
        wall(f"{base}_wall", texture)
        block(f"{base}_wall", f"{title} Brick Wall", "minecraft:brick_wall", "bricks")
        for end in ("stairs", "walls"):
            one = f"{base}_{'wall' if end == 'walls' else end}"
            tag(f"minecraft/tags/block/{end}", one); tag(f"minecraft/tags/item/{end}", one)
        tag("minecraft/tags/block/slabs", f"{base}_slab")
        if not kind:
            stone = "create:" + STONES[color]
            shaped(name, name, 4, ["bbb", "bab", "bbb"], {"b": "minecraft:brick", "a": stone}, stone)
        if kind == "mossy":
            for part in ("vine", "moss_block"):
                shapeless(f"{name}_from_{part}", name, 1, [full(plain), f"minecraft:{part}"], full(plain))
        if kind == "cracked":
            for way, time in (("smelting", 200), ("blasting", 100)):
                recipe(f"{name}_from_{short(plain)}_{way}", {"type": f"minecraft:{way}", "category": "blocks", "cookingtime": time, "experience": 0.1,
                       "ingredient": full(plain), "result": {"count": 1, "id": full(name)}}, "building_blocks", full(plain))
        for one, n, pattern in ((f"{base}_stairs", 4, ["X  ", "XX ", "XXX"]), (f"{base}_slab", 6, ["XXX"]), (f"{base}_wall", 6, ["XXX", "XXX"])):
            shaped(one, one, n, pattern, {"X": full(name)}, full(name), group=None if one.endswith("wall") else NS)
        others = [] if kind in ("cracked", "mossy") else [k for k in TYPES[:5] if k != kind]
        same = lambda end: [(named(k, end), 1) for k in others if not (color == "red" and not k)]
        if others: stonecutting(name, [(whole(k), 1) for k in others])
        stonecutting(f"{base}_stairs", [(name, 1)] + [(whole(k), 1) for k in others] + same("brick_stairs"))
        stonecutting(f"{base}_slab", [(name, 2)] + [(whole(k), 2) for k in others] + same("brick_slab"))
        stonecutting(f"{base}_wall", [(name, 1)] + [(whole(k), 1) for k in others] + same("brick_wall"))


def item(name, title, *tags, tab="props", **more):
    write(f"data/{NS}/horizon/item/{name}.json", {"template": "minecraft:paper", **more})
    picture(f"item/{name}")
    model(f"item/{name}", "minecraft:item/generated", layer0=f"{NS}:item/{name}")
    item_model(name, f"item/{name}")
    LANG[f"item.{NS}.{name}"] = title
    if tab: TABS[tab].append(full(name))
    for t in tags: tag(f"c/tags/item/{t}", name)
    for t in tags: tag(f"c/tags/item/{t.split('/')[0]}", "#c:" + t)


def storage(small, big):
    shaped(f"{short(big)}_from_{short(small)}", big, 1, ["XXX"] * 3, {"X": full(small)}, full(small), "misc")
    shapeless(f"{short(small)}_from_{short(big)}", small, 9, [full(big)], full(big), "misc")


for color in STONES: bricks(color)

item("industrial_iron_ingot", "Industrial Iron Ingot", "ingots/industrial_iron")
item("industrial_iron_nugget", "Industrial Iron Nugget", "nuggets/industrial_iron")
item("netherite_nugget", "Netherite Nugget", "nuggets/netherite", components={"minecraft:damage_resistant": {"types": "#minecraft:is_fire"}})
item("andesite_sheet", "Andesite Alloy Sheet", "plates/andesite_alloy")
item("zinc_sheet", "Zinc Sheet", "plates/zinc")
item("industrial_iron_sheet", "Industrial Iron Sheet", "plates/industrial_iron")
storage("industrial_iron_ingot", "create:industrial_iron_block")
storage("industrial_iron_nugget", "industrial_iron_ingot")
storage("netherite_nugget", "minecraft:netherite_ingot")
for name in ("andesite_sheet", "industrial_iron_sheet", "zinc_sheet"):
    j = load(f"{RES}/data/{NS}/recipe/pressing/{name}.json")
    j["ingredients"] = [i.get("item") or "#" + i["tag"] for i in j["ingredients"]]
    recipe(f"pressing/{name}", j)
for path in ("block/storage_blocks/andesite", "block/storage_blocks/industrial_iron", "item/ingots/andesite_alloy",
             "item/storage_blocks/andesite_alloy", "item/storage_blocks/industrial_iron"):
    for one in load(f"{RES}/data/c/tags/{path}.json")["values"]: tag(f"c/tags/{path}", one)

METALS = {
    "Andesite": ("create:andesite_alloy", "andesite_alloy"),
    "Zinc": ("create:zinc_ingot", "zinc"),
    "Copper": ("minecraft:copper_ingot", "copper"),
    "Brass": ("create:brass_ingot", "brass"),
    "Iron": ("minecraft:iron_ingot", "iron"),
    "Industrial Iron": (f"{NS}:industrial_iron_ingot", "industrial_iron"),
}
COIN_METALS = ("Zinc", "Copper", "Brass", "Iron", "Industrial Iron", "Gold", "Netherite")
STRONG = {"hardness": 5.0, "explosion_resistance": 6.0, "requires_tool": True, "sounds": "minecraft:netherite_block"}
STRONG_NO_OCC = STRONG | {"occludes": False}
PAL = "block/palettes"


def own_model(rel, fix_decal=False):
    to = f"assets/{NS}/models/{rel}.json"
    j = load(f"{RES}/{to}")
    if fix_decal and "textures" in j:
        j["textures"] = {k: v.replace("palettes/decal/", "palettes/decals/") for k, v in j["textures"].items()}
    write(to, j)


def flat(name, *layers):
    model(f"item/{name}", "minecraft:item/generated", **{f"layer{i}": t for i, t in enumerate(layers)})
    item_model(name, f"item/{name}")


def shown(at, y=0, x=0, when=None):
    j = {"apply": apply(at, x, y)}
    return {"when": when} | j if when else j


def bars(metal, m, ingot, plate):
    base, dir_ = f"{m}_bars", f"{PAL}/metal_bars"
    bar = "minecraft:block/iron_bars" if metal == "Iron" else full(f"{dir_}/{base}")
    post = bar + ("_post" if metal == "Industrial Iron" else "")
    if metal != "Iron": picture(f"{dir_}/{base}")
    if post != bar: picture(f"{dir_}/{base}_post")
    picture(f"{dir_}/{base}_overlay")
    over = full(f"{dir_}/{base}_overlay")
    for end, tex in (("side", bar), ("side_alt", bar), ("overlay", over), ("overlay_alt", over)):
        model(f"block/{base}_{end}", "minecraft:block/iron_bars_side" + ("_alt" if end.endswith("alt") else ""), bars=tex, edge=post, particle=post)
    model(f"block/{base}_post", "minecraft:block/iron_bars_post", bars=post, particle=post)
    model(f"block/{base}_post_ends", "minecraft:block/iron_bars_post_ends", edge=post, particle=post)
    none = {s: "false" for s in ("north", "south", "east", "west")}
    def sides(a, b): return [shown(a, 0, 0, {"north": "true"}), shown(a, 90, 0, {"east": "true"}), shown(b, 0, 0, {"south": "true"}), shown(b, 90, 0, {"west": "true"})]
    plain = [shown(f"{base}_post", when=none), shown(f"{base}_post_ends")] + sides(f"{base}_side", f"{base}_side_alt")
    for suf in ("", "_overlay"):
        if metal == "Iron" and not suf: continue
        name = base + suf
        states(name, {"multipart": plain + (sides(f"{base}_overlay", f"{base}_overlay_alt") if suf else [])})
        flat(name, *([bar, over] if suf else [bar]))
        block(name, f"{metal} Bars" + (" Overlay" if suf else ""), "minecraft:iron_bars", "props", properties=STRONG)
        tag("minecraft/tags/block/bars", name)
        if not suf: tag("create/tags/block/fan_transparent", name)
        stonecutting(name, [(ingot, 4)])
        if suf: shaped(name, name, 16, ["ppp", "ppp"], {"p": plate}, plate, "decorations")
        elif metal != "Copper": shaped(name, name, 16, ["bbb", "bbb"], {"b": ingot}, ingot, "decorations")


def ladder(metal, m, ingot):
    name, art = f"{m}_ladder", f"{PAL}/ladders/ladder_{m}"
    picture(art); picture(art + "_hoop")
    model(f"block/{name}", f"{NS}:block/ladder", **{"0": full(art + "_hoop"), "1": full(art), "particle": full(art)})
    states(name, {"variants": {f"facing={f}": apply(name, 0, (yaw + 180) % 360) for f, yaw in YROT.items()}})
    flat(name, full(art))
    block(name, f"{metal} Ladder", "minecraft:ladder", "props", properties={"sounds": "minecraft:copper_block"}, components={"!minecraft:cooking_fuel": {}})
    tag("minecraft/tags/block/climbable", name)
    stonecutting(name, [(ingot, 2)])


DOOR = {"hardness": 5.0, "explosion_resistance": 5.0, "requires_tool": True, "sounds": "minecraft:netherite_block", "occludes": False}


def door(metal, m, locked, made_of):
    name = f"{'locked_' if locked else ''}{m}_door"
    art = {part: f"{PAL}/doors/{name}_{part}" for part in ("bottom", "top")}
    for a in art.values(): picture(a)
    for half in art:
        for hinge in ("left", "right"):
            for end in ("", "_open"):
                model(f"block/{name}_{half}_{hinge}{end}", f"minecraft:block/door_{half}_{hinge}{end}", **{k: full(v) for k, v in art.items()})
    v = {}
    for f, yaw in YROT.items():
        for half, part in (("lower", "bottom"), ("upper", "top")):
            for hinge in ("left", "right"):
                for is_open in (False, True):
                    y = yaw + 90 + (90 if is_open else 0) + (180 if is_open and hinge == "right" else 0)
                    v[f"facing={f},half={half},hinge={hinge},open={str(is_open).lower()}"] = apply(f"{name}_{part}_{hinge}{'_open' if is_open else ''}", 0, y % 360)
    states(name, {"variants": v})
    picture(f"item/{name}")
    flat(name, f"{NS}:item/{name}")
    block(name, f"{'Locked ' if locked else ''}{metal} Door", "minecraft:iron_door", "props", properties=DOOR,
          only={"type": "minecraft:all_of", "terms": [{"type": "minecraft:survives_explosion"}, {"type": "minecraft:match_block", "blocks": full(name), "state": {"half": "lower"}}]})
    tag("minecraft/tags/block/doors", name); tag("minecraft/tags/item/doors", name)
    if locked: shapeless(name, name, 1, ["minecraft:redstone_torch", made_of], made_of, "decorations")
    else: shaped(name, name, 3, ["mm", "mm", "mm"], {"m": made_of}, made_of, "decorations")


def trapdoor(metal, m, ingot):
    name = f"{m}_trapdoor"
    art = f"{PAL}/doors/{name}"
    picture(art)
    for end in ("bottom", "top", "open"): model(f"block/{name}_{end}", f"minecraft:block/template_orientable_trapdoor_{end}", texture=full(art))
    model(f"item/{name}", "minecraft:block/template_trapdoor_bottom", texture=full(art))
    item_model(name, f"item/{name}")
    v = {}
    for f, yaw in YROT.items():
        for half in ("bottom", "top"):
            for is_open in ("false", "true"):
                flip = is_open == "true" and half == "top"
                v[f"facing={f},half={half},open={is_open}"] = apply(f"{name}_{'open' if is_open == 'true' else half}", 180 if flip else 0, (yaw + 180 + (180 if flip else 0)) % 360)
    states(name, {"variants": v})
    block(name, f"{metal} Trapdoor", "minecraft:iron_trapdoor", "props", properties=DOOR)
    tag("minecraft/tags/block/trapdoors", name); tag("minecraft/tags/item/trapdoors", name)
    shaped(name, name, 1, ["mm", "mm"], {"m": ingot}, ingot, "decorations")


# CTM atlas owned by createdeco itself
CTM = f"assets/{NS}/optifine/ctm/deco"
SHEETS = []


def rule(file, sheet, where, texture, sides, order, inner):
    lines = [f"matchBlocks={where}", f"matchTiles={texture}", "method=ctm", "faces=" + " ".join(sides), "connect=block"]
    if inner: lines.append("innerSeams=true")
    lines += [f"horizon.connectBlocks={where}", "orient=none", "tiles=" + " ".join(f"{NS}:gui/atlases/deco_ctm/{NS}/{short(sheet)}/{t}" for t in order)]
    os.makedirs(CTM, exist_ok=True)
    with open(f"{CTM}/{file}.properties", "w", encoding="utf8", newline="\n") as f: f.write("# Made by tools/import_create_deco.py\n" + "\n".join(lines) + "\n")


def joined(name, sheet, where, texture, inner):
    if sheet not in SHEETS: SHEETS.append(sheet)
    by = {}
    for side in ("north", "south", "west", "east"):
        by.setdefault(gen_ctm.tiles(gen_ctm.vertical, side, gen_ctm.frame(side)), []).append(side)
    for i, (order, sides) in enumerate(by.items()): rule(f"{name}_{i}", sheet, where, texture, sides, order, inner)


SILK = "minecraft:tool/can_silk_touch"


def window(metal, m, ingots):
    name, dir_ = f"{m}_window", f"{PAL}/windows"
    for end in ("", "_end", "_connected"): picture(f"{dir_}/{name}{end}")
    side, end = full(f"{dir_}/{name}"), full(f"{dir_}/{name}_end")
    model(f"block/{name}", "minecraft:block/cube_column", side=side, end=end)
    states(name, {"variants": {"": apply(name)}})
    item_model(name, f"block/{name}")
    block(name, f"{metal} Window", "minecraft:glass", "props", only=SILK, pickaxe=False)
    tag("minecraft/tags/block/impermeable", name); tag("c/tags/block/glass_blocks", name)
    joined(name, f"{dir_}/{name}", full(name), side, True)
    shaped(name, name, 2, [" # ", "#X#"], {"#": ingots, "X": "#c:glass_blocks/colorless"}, ingots)
    pane = f"{name}_pane"
    for part in ("post", "side", "side_alt", "noside", "noside_alt"): model(f"block/{pane}_{part}", f"{NS}:block/connected_glass_pane/{part}", pane=side, edge=end)
    parts = [shown(f"{pane}_post")]
    for f, yes, no, y_yes, y_no in (("north", "side", "noside", 0, 0), ("east", "side", "noside_alt", 90, 0), ("south", "side_alt", "noside_alt", 0, 90), ("west", "side_alt", "noside", 90, 270)):
        parts += [shown(f"{pane}_{yes}", y_yes, 0, {f: "true"}), shown(f"{pane}_{no}", y_no, 0, {f: "false"})]
    states(pane, {"multipart": parts})
    model(f"item/{pane}", f"{NS}:item/pane", pane=side, edge=end)
    item_model(pane, f"item/{pane}")
    block(pane, f"{metal} Window Pane", "minecraft:glass_pane", "props", only=SILK, pickaxe=False)
    tag("c/tags/block/glass_panes", pane); tag("c/tags/item/glass_panes", pane)
    joined(pane, f"{dir_}/{name}", full(pane), side, False)
    shaped(pane, pane, 16, ["###", "###"], {"#": full(name)}, full(name))


LIGHTS = {"yellow": ("default", "torch"), "red": ("redstone", "redstone_torch"), "green": ("green", "glow_berries"), "blue": ("soul", "soul_torch")}
AXES = {"up": (5, 0, 5, 11, 8, 11), "down": (5, 8, 5, 11, 16, 11), "east": (0, 5, 5, 8, 11, 11), "west": (8, 5, 5, 16, 11, 11), "south": (5, 5, 0, 11, 11, 8), "north": (5, 5, 8, 11, 11, 16)}
TURNS = {"up": (0, 0), "down": (180, 0), "north": (90, 0), "south": (90, 180), "west": (90, 270), "east": (90, 90)}


def lamp(metal, m, color, plate, top):
    name, dir_ = f"{color}_{m}_lamp", f"{PAL}/cage_lamp"
    light, torch = LIGHTS[color]
    cage = f"{dir_}/{m}_lamp"
    for p in (cage, f"{dir_}/light_{light}", f"{dir_}/light_{light}_off"): picture(p)
    for end in ("", "_off"): model(f"block/{name}{end}", f"{NS}:block/cage_lamp", cage=full(cage), lamp=full(f"{dir_}/light_{light}{end}"), particle=full(cage))
    states(name, {"variants": {f"facing={f},lit={lit}": apply(name + ("" if lit == "true" else "_off"), *turn) for f, turn in TURNS.items() for lit in ("true", "false")}})
    item_model(name, f"block/{name}")
    boolean = {"type": "boolean"}
    block(name, f"{color.capitalize()} {metal} Cage Lamp", "minecraft:heavy_core", "props",
          properties={"hardness": 0.5, "explosion_resistance": 0.5, "requires_tool": False, "sounds": "minecraft:lantern", "occludes": False},
          state_properties={"facing": {"type": "enum", "values": list(TURNS)}, "inverted": boolean, "lit": boolean},
          default_state={"facing": "up", "inverted": "false", "lit": "false"},
          state_light={"properties": ["lit"], "values": {"true": 15, "false": 0}},
          shapes={"properties": ["facing"], "values": {f: [[v / 16 for v in b]] for f, b in AXES.items()}})
    shaped(name, name, 1, ["n", "t", "p"], {"n": top, "t": f"minecraft:{torch}", "p": plate}, plate, "decorations")


def sheet_metal(metal, m, plate):
    name = f"{m}_sheet_metal"
    art = f"{PAL}/sheet_metal/{name}"
    for end in ("", "_top", "_connected"): picture(art + end)
    model(f"block/{name}", "minecraft:block/cube_column", side=full(art), end=full(art + "_top"))
    model(f"block/{name}_horizontal", "minecraft:block/cube_column_horizontal", side=full(art), end=full(art + "_top"))
    states(name, {"variants": {"axis=x": apply(f"{name}_horizontal", 90, 90), "axis=y": apply(name), "axis=z": apply(f"{name}_horizontal", 90, 0)}})
    item_model(name, f"block/{name}")
    ways = ("north", "south", "east", "west")
    block(name, f"{metal} Sheet Metal", "minecraft:quartz_pillar", "props", properties=STRONG,
          state_properties={w: {"type": "boolean"} for w in ways}, default_state={w: "false" for w in ways})
    if art not in SHEETS: SHEETS.append(art)
    count = 0
    for axis in "xyz":
        by = {}
        for side in gen_ctm.VECTORS:
            if gen_ctm.axis_of(side) == axis: continue
            by.setdefault(gen_ctm.tiles(gen_ctm.vertical, side, gen_ctm.pillar(name, axis, side, art)[2]), []).append(side)
        for order, sides in by.items():
            rule(f"{name}_{count}", art, f"{full(name)}:axis={axis}", full(art), sides, order, False)
            count += 1
    shaped(name, name, 4, ["mm", "mm"], {"m": plate}, plate, "decorations")


def hull(metal, m, plate, solid):
    name = f"{m}_hull"
    front, side = f"{PAL}/hull/{name}_front", f"{PAL}/hull/{name}_side"
    picture(front); picture(side)
    model(f"block/{name}", f"{NS}:block/train_hull", **{"0": full(front), "1": full(side), "particle": full(front)})
    turns = {"down": (270, 0), "up": (90, 0), "south": (0, 0), "west": (0, 90), "north": (0, 180), "east": (0, 270)}
    states(name, {"variants": {f"facing={f}": apply(name, *turn) for f, turn in turns.items()}})
    item_model(name, f"block/{name}")
    lo, hi = 0.125, 0.875
    walls = [[0, 0, 0, 1, lo, 1], [0, hi, 0, 1, 1, 1], [0, lo, 0, 1, hi, lo], [0, lo, hi, 1, hi, 1], [0, lo, lo, lo, hi, hi], [hi, lo, lo, 1, hi, hi]]
    block(name, f"{metal} Train Hull", "minecraft:iron_block", "props", properties=STRONG_NO_OCC,
          state_properties={"facing": {"type": "enum", "values": list(turns)}}, default_state={"facing": "north"},
          shapes={"properties": [], "values": {}, "default": walls})
    tag("minecraft/tags/block/stairs", name)
    shaped(name, name, 2, [" m ", "mpm", " m "], {"m": plate, "p": solid}, solid, "decorations")
    stonecutting(name, [(solid, 1)])


def mesh_fence(metal, m, ingot, plate):
    name, mesh = f"{m}_mesh_fence", f"{PAL}/chain_link_fence/{m}_chain_link"
    picture(mesh)
    model(f"block/{name}_post", "minecraft:block/fence_post", texture=full(f"{PAL}/sheet_metal/{m}_sheet_metal"))
    model(f"block/{name}_side", f"{NS}:block/chainlink_fence_side", particle=full(mesh), **{"0": full(mesh)})
    ways = ("north", "south", "east", "west")
    ends = [{w: str(w == only).lower() for w in ways} for only in (None, *ways)]
    corners = [{a: "true", b: "true"} for a in ("north", "south") for b in ("east", "west")]
    states(name, {"multipart": [shown(f"{name}_post", when={"OR": ends + corners + [{"up": "true"}]})]
                  + [shown(f"{name}_side", y, 0, {w: "true"}) for w, y in (("east", 0), ("south", 90), ("west", 180), ("north", 270))]})
    flat(name, full(mesh))
    block(name, f"{metal} Mesh Fence", "minecraft:nether_brick_fence", "props", properties=STRONG | {"sounds": "minecraft:iron_chain"},
          state_properties={"up": {"type": "boolean"}}, default_state={"up": "false"})
    tag("minecraft/tags/block/fences", name); tag("minecraft/tags/item/fences", name)
    shaped(name, name, 16, ["psp", "psp"], {"p": plate, "s": "minecraft:string"}, plate, "decorations")
    stonecutting(name, [(ingot, 4)])


# ───────────────────────── NEW FAMILIES ─────────────────────────

def catwalks(metal, m, ingot, plate):
    cat_tex = f"{PAL}/catwalks/{m}_catwalk"
    rail_tex = f"{PAL}/catwalks/{m}_catwalk_rail"
    stair_tex = f"{PAL}/catwalks/{m}_catwalk_stairs"
    sup_tex = f"{PAL}/support/{m}_support"
    for p in (cat_tex, rail_tex, stair_tex, sup_tex):
        picture(p)
    bar_item = "minecraft:iron_bars" if metal == "Iron" else full(f"{m}_bars")

    # 1. Catwalk
    cw = f"{m}_catwalk"
    model(f"block/{cw}", f"{NS}:block/catwalk_top", **{"2": full(cat_tex), "particle": full(cat_tex)})
    model(f"block/{cw}_support", f"{NS}:block/catwalk_support", **{"0": full(sup_tex), "particle": full(sup_tex)})
    model(f"item/{cw}", "minecraft:block/template_trapdoor_bottom", texture=full(cat_tex))
    item_model(cw, f"item/{cw}")
    states(cw, {"multipart": [
        {"apply": apply(cw)},
        {"when": {"bottom": "true"}, "apply": apply(f"{cw}_support")},
    ]})
    block(cw, f"{metal} Catwalk", "minecraft:heavy_core", "props", properties=STRONG_NO_OCC,
          state_properties={"bottom": {"type": "boolean"}},
          default_state={"bottom": "false"},
          shapes={"properties": ["bottom"], "values": {
              "false": [px(0, 14, 0, 16, 16, 16)],
              "true": [[0.0, 0.0, 0.0, 1.0, 1.0, 1.0]],
          }})
    tag("create/tags/block/fan_transparent", cw)
    shaped(f"{cw}_crafting", cw, 4, [" p ", "pBp", " p "], {"p": plate, "B": bar_item}, plate, "decorations")
    if metal in ("Andesite", "Copper", "Brass"):
        shaped(f"{cw}_crafting_create", cw, 4, [" p ", "pBp", " p "], {"p": plate, "B": f"create:{m}_bars"}, plate, "decorations")
    stonecutting(cw, [(ingot, 4)])

    # 2. Catwalk Stairs
    st = f"{m}_catwalk_stairs"
    for suf in ("", "_rail_left", "_rail_right"):
        own_model(f"block/{st}{suf}")
    states(st, load(f"{RES}/assets/{NS}/blockstates/{st}.json"))
    item_model(st, f"block/{st}")
    stair_base_n = [px(0, 14, 8, 16, 16, 16), px(0, 6, 0, 16, 8, 8)]
    rail_l_n = [px(14, 0, 0, 16, 16, 4), px(14, 4, 4, 16, 16, 8), px(14, 8, 8, 16, 16, 12), px(14, 12, 12, 16, 16, 16)]
    rail_r_n = [px(0, 0, 0, 2, 16, 4), px(0, 4, 4, 2, 16, 8), px(0, 8, 8, 2, 16, 12), px(0, 12, 12, 2, 16, 16)]
    st_shapes = {}
    for f, rot in (("north", 0), ("east", 1), ("south", 2), ("west", 3)):
        for rl in ("false", "true"):
            for rr in ("false", "true"):
                boxes = list(stair_base_n)
                if rl == "true": boxes += rail_l_n
                if rr == "true": boxes += rail_r_n
                st_shapes[f"{f},{rl},{rr}"] = [rot_box_cw_y(b, rot) for b in boxes]
    stair_pools = [
        {"rolls": 1.0, "entries": [{"type": "minecraft:item", "name": full(st)}], "condition": {"type": "minecraft:survives_explosion"}},
        {"rolls": 1.0, "entries": [{"type": "minecraft:item", "name": full(f"{m}_catwalk_railing")}],
         "condition": {"type": "minecraft:all_of", "terms": [{"type": "minecraft:survives_explosion"}, {"type": "minecraft:match_block", "blocks": full(st), "state": {"railing_left": "true"}}]}},
        {"rolls": 1.0, "entries": [{"type": "minecraft:item", "name": full(f"{m}_catwalk_railing")}],
         "condition": {"type": "minecraft:all_of", "terms": [{"type": "minecraft:survives_explosion"}, {"type": "minecraft:match_block", "blocks": full(st), "state": {"railing_right": "true"}}]}},
    ]
    block(st, f"{metal} Catwalk Stairs", "minecraft:heavy_core", "props", properties=STRONG_NO_OCC,
          custom_pools=stair_pools,
          state_properties={
              "facing": {"type": "enum", "values": ["north", "south", "east", "west"]},
              "railing_left": {"type": "boolean"},
              "railing_right": {"type": "boolean"},
          },
          default_state={"facing": "north", "railing_left": "false", "railing_right": "false"},
          shapes={"properties": ["facing", "railing_left", "railing_right"], "values": st_shapes})
    tag("create/tags/block/fan_transparent", st)
    tag(f"{NS}/tags/block/catwalk_stairs", st)
    shaped(st, st, 2, [" c", "cb"], {"c": full(cw), "b": bar_item}, full(cw), "decorations")
    stonecutting(st, [(ingot, 2)])

    # 3. Catwalk Railing
    rl = f"{m}_catwalk_railing"
    model(f"block/{rl}", f"{NS}:block/catwalk_rail", **{"3": full(rail_tex), "particle": full(rail_tex)})
    item_model(rl, f"block/{rl}")
    states(rl, {"multipart": [
        {"when": {"north": "true"}, "apply": apply(rl, 0, 90)},
        {"when": {"south": "true"}, "apply": apply(rl, 0, 270)},
        {"when": {"east": "true"}, "apply": apply(rl, 0, 180)},
        {"when": {"west": "true"}, "apply": apply(rl, 0, 0)},
    ]})
    rl_boxes = {"north": px(0, 0, 0, 16, 14, 2), "south": px(0, 0, 14, 16, 14, 16), "east": px(14, 0, 0, 16, 14, 16), "west": px(0, 0, 0, 2, 14, 16)}
    rl_shapes = {}
    for n in ("false", "true"):
        for s in ("false", "true"):
            for e in ("false", "true"):
                for w in ("false", "true"):
                    b = []
                    if n == "true": b.append(rl_boxes["north"])
                    if s == "true": b.append(rl_boxes["south"])
                    if e == "true": b.append(rl_boxes["east"])
                    if w == "true": b.append(rl_boxes["west"])
                    rl_shapes[f"{n},{s},{e},{w}"] = b if b else [rl_boxes["north"]]
    rl_pools = [
        {"rolls": 1.0, "entries": [{"type": "minecraft:item", "name": full(rl)}],
         "condition": {"type": "minecraft:all_of", "terms": [{"type": "minecraft:survives_explosion"}, {"type": "minecraft:match_block", "blocks": full(rl), "state": {d: "true"}}]}}
        for d in ("north", "south", "east", "west")
    ]
    block(rl, f"{metal} Catwalk Railing", "minecraft:heavy_core", "props", properties=STRONG_NO_OCC,
          custom_pools=rl_pools,
          state_properties={d: {"type": "boolean"} for d in ("north", "south", "east", "west")},
          default_state={"north": "true", "south": "false", "east": "false", "west": "false"},
          shapes={"properties": ["north", "south", "east", "west"], "values": rl_shapes})
    tag("create/tags/block/fan_transparent", rl)
    shaped(f"{rl}_crafting", rl, 8, ["ppp", "B B", "B B"], {"p": plate, "B": bar_item}, plate, "decorations")
    stonecutting(rl, [(ingot, 8)])

    # 4. Support
    sup = f"{m}_support"
    model(f"block/{sup}", f"{NS}:block/support", **{"0": full(sup_tex), "particle": full(sup_tex)})
    item_model(sup, f"block/{sup}")
    sup_turns = {"up": (0, 0), "down": (180, 0), "north": (90, 180), "south": (90, 0), "west": (90, 90), "east": (90, 270)}
    states(sup, {"variants": {f"facing={f}": apply(sup, *turn) for f, turn in sup_turns.items()}})
    s_n, s_s = px(0, 0, 0, 16, 16, 2), px(0, 0, 14, 16, 16, 16)
    s_e, s_w = px(0, 0, 0, 2, 16, 16), px(14, 0, 0, 16, 16, 16)
    s_u, s_d = px(0, 14, 0, 16, 16, 16), px(0, 0, 0, 16, 2, 16)
    sup_shapes = {
        "east": [s_u, s_d, s_n, s_s], "west": [s_u, s_d, s_n, s_s],
        "north": [s_e, s_w, s_u, s_d], "south": [s_e, s_w, s_u, s_d],
        "up": [s_e, s_w, s_n, s_s], "down": [s_e, s_w, s_n, s_s],
    }
    block(sup, f"{metal} Support", "minecraft:heavy_core", "props", properties=STRONG_NO_OCC,
          state_properties={"facing": {"type": "enum", "values": list(sup_turns)}},
          default_state={"facing": "up"},
          shapes={"properties": ["facing"], "values": sup_shapes})
    shaped(sup, sup, 4, [" b ", "b b", " b "], {"b": ingot}, ingot, "decorations")

    # 5. Support Wedge
    wdg = f"{m}_support_wedge"
    wdg_tex = f"{PAL}/support_wedges/{wdg}"
    picture(wdg_tex)
    model(f"block/{wdg}", f"{NS}:block/support_wedge", **{"0": full(wdg_tex), "particle": full(wdg_tex)})
    model(f"block/{wdg}_horizontal", f"{NS}:block/support_wedge_horizontal", **{"0": full(wdg_tex), "particle": full(wdg_tex)})
    item_model(wdg, f"block/{wdg}")
    wdg_vars = {}
    wdg_rot = {
        "north": {1: (0, 0, False), 2: (0, 270, True), 3: (270, 0, False), 4: (0, 0, True)},
        "south": {1: (0, 180, False), 2: (0, 180, True), 3: (270, 180, False), 4: (0, 90, True)},
        "east":  {1: (0, 90, False), 2: (0, 0, True), 3: (270, 90, False), 4: (0, 90, True)},
        "west":  {1: (0, 270, False), 2: (0, 270, True), 3: (270, 270, False), 4: (0, 180, True)},
    }
    for f, by_o in wdg_rot.items():
        for o, (rx, ry, horiz) in by_o.items():
            wdg_vars[f"facing={f},orientation={o}"] = apply(wdg + ("_horizontal" if horiz else ""), rx, ry)
    states(wdg, {"variants": wdg_vars})
    wdg_shapes = {
        "north,1": [px(5, 8, 14, 11, 14, 16), px(5, 14, 8, 11, 16, 16)],
        "north,2": [px(8, 5, 14, 14, 11, 16), px(14, 5, 8, 16, 11, 16)],
        "north,3": [px(5, 2, 14, 11, 8, 16), px(5, 0, 8, 11, 2, 16)],
        "north,4": [px(2, 5, 14, 8, 11, 16), px(0, 5, 8, 2, 11, 16)],
        "south,1": [px(5, 8, 0, 11, 14, 2), px(5, 14, 0, 11, 16, 8)],
        "south,2": [px(8, 5, 0, 14, 11, 2), px(14, 5, 0, 16, 11, 8)],
        "south,3": [px(5, 2, 0, 11, 8, 2), px(5, 0, 0, 11, 2, 8)],
        "south,4": [px(2, 5, 0, 8, 11, 2), px(0, 5, 0, 2, 11, 8)],
        "east,1":  [px(0, 8, 5, 2, 14, 11), px(0, 14, 5, 8, 16, 11)],
        "east,2":  [px(0, 5, 8, 2, 11, 14), px(0, 5, 14, 8, 11, 16)],
        "east,3":  [px(0, 2, 5, 2, 8, 11), px(0, 0, 5, 8, 2, 11)],
        "east,4":  [px(0, 5, 2, 2, 11, 8), px(0, 5, 0, 8, 11, 2)],
        "west,1":  [px(14, 8, 5, 16, 14, 11), px(8, 14, 5, 16, 16, 11)],
        "west,2":  [px(14, 5, 8, 16, 11, 14), px(8, 5, 14, 16, 11, 16)],
        "west,3":  [px(14, 2, 5, 16, 8, 11), px(8, 0, 5, 16, 2, 11)],
        "west,4":  [px(14, 5, 2, 16, 11, 8), px(8, 5, 0, 16, 11, 2)],
    }
    block(wdg, f"{metal} Support Wedge", "minecraft:heavy_core", "props", properties=STRONG_NO_OCC,
          state_properties={"facing": {"type": "enum", "values": ["north", "south", "east", "west"]}, "orientation": {"type": "int", "min": 1, "max": 4}},
          default_state={"facing": "north", "orientation": "1"},
          shapes={"properties": ["facing", "orientation"], "values": wdg_shapes})
    shaped(wdg, wdg, 3, [" p", "pp"], {"p": plate}, plate, "decorations")
    stonecutting(wdg, [(ingot, 4)])

    # 6. Encased Shafts & Pipes (itemless blocks, drops casing + shaft/pipe)
    def enc_pools(casing, inner):
        return [
            {"rolls": 1.0, "entries": [{"type": "minecraft:item", "name": full(casing)}], "condition": {"type": "minecraft:survives_explosion"}},
            {"rolls": 1.0, "entries": [{"type": "minecraft:item", "name": inner}], "condition": {"type": "minecraft:survives_explosion"}},
        ]

    # 6a. Catwalk Encased Shaft
    cw_shaft = f"{m}_catwalk_encased_shaft"
    states(cw_shaft, {"multipart": [
        {"apply": apply(cw)},
        {"when": {"bottom": "true"}, "apply": apply(f"{cw}_support")},
    ]})
    block(cw_shaft, f"{metal} Catwalk Encased Shaft", "minecraft:heavy_core", None, properties=STRONG_NO_OCC,
          item=False, custom_pools=enc_pools(cw, "create:shaft"),
          state_properties={"horizontal_axis": {"type": "enum", "values": ["x", "z"]}, "bottom": {"type": "boolean"}},
          default_state={"horizontal_axis": "x", "bottom": "false"},
          shapes={"properties": ["horizontal_axis"], "values": {
              "x": [px(0, 14, 0, 16, 16, 16), px(0, 5, 5, 16, 11, 11)],
              "z": [px(0, 14, 0, 16, 16, 16), px(5, 5, 0, 11, 11, 16)],
          }})

    # 6b. Support Encased Shaft
    sup_shaft = f"{m}_support_encased_shaft"
    states(sup_shaft, {"variants": {f"facing={f}": apply(sup, *turn) for f, turn in sup_turns.items()}})
    block(sup_shaft, f"{metal} Support Encased Shaft", "minecraft:heavy_core", None, properties=STRONG_NO_OCC,
          item=False, custom_pools=enc_pools(sup, "create:shaft"),
          state_properties={"facing": {"type": "enum", "values": list(sup_turns)}},
          default_state={"facing": "up"})

    # 6c. Catwalk Encased Pipe
    cw_pipe = f"{m}_catwalk_encased_pipe"
    states(cw_pipe, load(f"{RES}/assets/{NS}/blockstates/{cw_pipe}.json"))
    block(cw_pipe, f"{metal} Catwalk Encased Pipe", "minecraft:heavy_core", None, properties=STRONG_NO_OCC,
          item=False, custom_pools=enc_pools(cw, "create:fluid_pipe"),
          state_properties={d: {"type": "boolean"} for d in ("up", "down", "north", "south", "east", "west")},
          default_state={d: "false" for d in ("up", "down", "north", "south", "east", "west")})

    # 6d. Catwalk Encased Glass Pipe
    cw_gpipe = f"{m}_catwalk_encased_glass_pipe"
    states(cw_gpipe, {"multipart": [
        {"apply": apply(cw)},
        {"when": {"axis": "x"}, "apply": apply("create:block/fluid_pipe/window", 90, 90)},
        {"when": {"axis": "z"}, "apply": apply("create:block/fluid_pipe/window", 90, 0)},
        {"when": {"axis": "y"}, "apply": apply("create:block/fluid_pipe/window", 0, 0)},
    ]})
    block(cw_gpipe, f"{metal} Catwalk Encased Glass Pipe", "minecraft:heavy_core", None, properties=STRONG_NO_OCC,
          item=False, custom_pools=enc_pools(cw, "create:fluid_pipe"),
          state_properties={"axis": {"type": "enum", "values": ["x", "y", "z"]}},
          default_state={"axis": "x"})

    # 6e. Support Encased Pipe
    sup_pipe = f"{m}_support_encased_pipe"
    sp_parts = []
    for f, turn in sup_turns.items():
        sp_parts.append({"when": {"facing": f}, "apply": apply(sup, *turn)})
        rx = 0 if f in ("up", "down") else 90
        ry = 90 if f in ("east", "west") else 0
        sp_parts.append({"when": {"facing": f, "window": "true"}, "apply": apply("create:block/fluid_pipe/window", rx, ry)})
        sp_parts.append({"when": {"facing": f, "window": "false"}, "apply": apply("axis_pipe", rx, ry)})
    states(sup_pipe, {"multipart": sp_parts})
    block(sup_pipe, f"{metal} Support Encased Pipe", "minecraft:heavy_core", None, properties=STRONG_NO_OCC,
          item=False, custom_pools=enc_pools(sup, "create:fluid_pipe"),
          state_properties={"facing": {"type": "enum", "values": list(sup_turns)}, "window": {"type": "boolean"}},
          default_state={"facing": "up", "window": "false"})


DECAL_TYPES = [
    ("warning", "Warning"), ("creeper", "Creeper"), ("skull", "Skull"), ("flow", "Flow"),
    ("ice", "Ice"), ("radioactive", "Radioactive"),
    ("top_left", "Up Left Arrow"), ("up", "Up Arrow"), ("top_right", "Up Right Arrow"),
    ("left", "Left Arrow"), ("cross", "Cross"), ("right", "Right Arrow"),
    ("down_left", "Down Left Arrow"), ("down", "Down Arrow"), ("down_right", "Down Right Arrow"),
    ("fluid", "Fluid"), ("fire", "Fire"), ("electrical", "Electrical"),
    ("fire_diamond", "Fire Diamond"), ("no_entry", "No Entry"),
]


def decals():
    picture(f"{PAL}/decals/decal_back")
    decal_rot = {
        ("floor", "east"): (90, 90), ("floor", "west"): (90, 270), ("floor", "south"): (90, 180), ("floor", "north"): (90, 0),
        ("wall", "east"): (0, 270), ("wall", "west"): (0, 90), ("wall", "south"): (0, 0), ("wall", "north"): (0, 180),
        ("ceiling", "east"): (270, 90), ("ceiling", "west"): (270, 270), ("ceiling", "south"): (270, 180), ("ceiling", "north"): (270, 0),
    }
    decal_shapes = {
        "ceiling,north": [px(2, 14, 2, 14, 16, 14)], "ceiling,south": [px(2, 14, 2, 14, 16, 14)],
        "ceiling,east": [px(2, 14, 2, 14, 16, 14)], "ceiling,west": [px(2, 14, 2, 14, 16, 14)],
        "floor,north": [px(2, 0, 2, 14, 2, 14)], "floor,south": [px(2, 0, 2, 14, 2, 14)],
        "floor,east": [px(2, 0, 2, 14, 2, 14)], "floor,west": [px(2, 0, 2, 14, 2, 14)],
        "wall,north": [px(2, 2, 14, 14, 14, 16)], "wall,south": [px(2, 2, 0, 14, 14, 2)],
        "wall,west": [px(14, 2, 2, 16, 14, 14)], "wall,east": [px(0, 2, 2, 2, 14, 14)],
    }
    for prefix, title in DECAL_TYPES:
        name = f"decal_{prefix}"
        tex = f"{PAL}/decals/{name}"
        picture(tex)
        model(f"block/{name}", f"{NS}:block/decal", **{"0": full(f"{PAL}/decals/decal_back"), "1": full(tex), "particle": full(tex)})
        item_model(name, f"block/{name}")
        states(name, {"variants": {f"face={fc},facing={dr}": apply(name, rx, ry) for (fc, dr), (rx, ry) in decal_rot.items()}})
        block(name, f"{title} Decal", "minecraft:heavy_core", "props", pickaxe=False,
              properties={"hardness": 0.0, "explosion_resistance": 2.0, "requires_tool": False, "sounds": "minecraft:lantern", "occludes": False},
              state_properties={"face": {"type": "enum", "values": ["floor", "wall", "ceiling"]}, "facing": {"type": "enum", "values": ["north", "south", "east", "west"]}},
              default_state={"face": "wall", "facing": "north"},
              shapes={"properties": ["face", "facing"], "values": decal_shapes})
        stonecutting(name, [("create:iron_sheet", 1)])


def coins():
    for metal in COIN_METALS:
        m = metal.lower().replace(" ", "_")
        fire = {"components": {"minecraft:damage_resistant": {"types": "#minecraft:is_fire"}}} if metal == "Netherite" else {}
        coin_id = f"{m}_coin"
        stack_id = f"{m}_coinstack"
        item(coin_id, f"{metal} Coin", **fire)
        item(stack_id, f"{metal} Coin Stack", **fire)
        shapeless(coin_id, coin_id, 4, [full(stack_id)], full(stack_id), "decorations")
        shapeless(stack_id, stack_id, 1, [full(coin_id)] * 4, full(coin_id), "decorations")

        # Coin stack block (itemless — placed via CoinStackItem `{m}_coinstack`, layers 1..8)
        for suf in ("side", "bottom", "top"):
            picture(f"block/{m}_coinstack_{suf}")
        vars_ = {}
        shapes_ = {}
        pools_ = []
        for layer in range(1, 9):
            model(f"block/{stack_id}_{layer}", f"{NS}:block/layers_bottom_top_{layer}",
                  side=full(f"block/{m}_coinstack_side"), bottom=full(f"block/{m}_coinstack_bottom"), top=full(f"block/{m}_coinstack_top"))
            vars_[f"layers={layer}"] = apply(f"{stack_id}_{layer}")
            shapes_[str(layer)] = [px(0, 0, 0, 16, layer * 2, 16)]
            pools_.append({
                "rolls": 1.0,
                "entries": [{"type": "minecraft:item", "name": full(coin_id), "modifier": {"type": "minecraft:set_count", "count": float(layer * 4)}}],
                "condition": {"type": "minecraft:all_of", "terms": [{"type": "minecraft:survives_explosion"}, {"type": "minecraft:match_block", "blocks": full(stack_id), "state": {"layers": str(layer)}}]},
            })
        states(stack_id, {"variants": vars_})
        block(stack_id, f"{metal} Coin Stack Block", "minecraft:heavy_core", None, pickaxe=False, item=False, custom_pools=pools_,
              properties={"hardness": 0.5, "explosion_resistance": 0.5, "requires_tool": False, "sounds": "minecraft:iron_chain", "occludes": False},
              state_properties={"layers": {"type": "int", "min": 1, "max": 8}},
              default_state={"layers": "1"},
              shapes={"properties": ["layers"], "values": shapes_})


def placards():
    tag(f"{NS}/tags/item/placards", "create:placard")
    placard_rot = {
        ("floor", "north"): (0, 0), ("floor", "east"): (0, 90), ("floor", "south"): (0, 180), ("floor", "west"): (0, 270),
        ("wall", "north"): (90, 0), ("wall", "east"): (90, 90), ("wall", "south"): (90, 180), ("wall", "west"): (90, 270),
        ("ceiling", "north"): (180, 180), ("ceiling", "east"): (180, 270), ("ceiling", "south"): (180, 0), ("ceiling", "west"): (180, 90),
    }
    placard_shapes = {
        "floor,north": [px(2, 0, 2, 14, 3, 14)], "floor,south": [px(2, 0, 2, 14, 3, 14)],
        "floor,west": [px(2, 0, 2, 14, 3, 14)], "floor,east": [px(2, 0, 2, 14, 3, 14)],
        "wall,north": [px(2, 2, 13, 14, 14, 16)], "wall,south": [px(2, 2, 0, 14, 14, 3)],
        "wall,west": [px(13, 2, 2, 16, 14, 14)], "wall,east": [px(0, 2, 2, 3, 14, 14)],
        "ceiling,north": [px(2, 13, 2, 14, 16, 14)], "ceiling,south": [px(2, 13, 2, 14, 16, 14)],
        "ceiling,west": [px(2, 13, 2, 14, 16, 14)], "ceiling,east": [px(2, 13, 2, 14, 16, 14)],
    }
    for color in DYE_COLORS:
        if color == "white": continue
        name = f"{color}_placard"
        tex = f"{PAL}/placard/{name}"
        picture(tex)
        model(f"block/{name}", f"{NS}:block/dyed_placard", **{"0": full(tex), "particle": full(tex)})
        item_model(name, f"block/{name}")
        states(name, {"variants": {f"face={fc},facing={dr}": apply(name, rx, ry) for (fc, dr), (rx, ry) in placard_rot.items()}})
        block(name, f"{nice(color)} Placard", "minecraft:heavy_core", "props",
              properties={"hardness": 3.0, "explosion_resistance": 6.0, "requires_tool": True, "sounds": "minecraft:copper_block", "occludes": False},
              state_properties={
                  "face": {"type": "enum", "values": ["floor", "wall", "ceiling"]},
                  "facing": {"type": "enum", "values": ["north", "south", "east", "west"]},
                  "powered": {"type": "boolean"},
              },
              default_state={"face": "wall", "facing": "north", "powered": "false"},
              shapes={"properties": ["face", "facing"], "values": placard_shapes})
        tag(f"{NS}/tags/item/placards", name)
        shapeless(name, name, 1, ["minecraft:item_frame", "create:brass_sheet", f"minecraft:{color}_dye"], "create:brass_sheet", "decorations")
        shapeless(f"{name}_from_dyeing", name, 1, [f"#{NS}:placards", f"minecraft:{color}_dye"], f"#{NS}:placards", "decorations", group="dye_placard")


def shipping_containers():
    for color in DYE_COLORS:
        name = f"{color}_shipping_container"
        base_dir = f"{PAL}/shipping_containers/{color}"
        for part in ("bottom", "front", "side", "top"):
            picture(f"{base_dir}/vault_{part}_small")
        model(f"block/{name}", f"{NS}:block/shipping_container", **{
            "0": full(f"{base_dir}/vault_bottom_small"),
            "1": full(f"{base_dir}/vault_front_small"),
            "2": full(f"{base_dir}/vault_side_small"),
            "3": full(f"{base_dir}/vault_top_small"),
            "particle": full(f"{base_dir}/vault_top_small"),
        })
        item_model(name, f"block/{name}")
        states(name, {"variants": {
            "axis=x": apply(name, 0, 90),
            "axis=z": apply(name, 0, 0),
        }})
        block(name, f"{nice(color)} Shipping Container", "minecraft:stone", "props",
              properties={"hardness": 5.0, "explosion_resistance": 1200.0, "requires_tool": True, "sounds": "minecraft:netherite_block"},
              state_properties={"axis": {"type": "enum", "values": ["x", "z"]}, "large": {"type": "boolean"}},
              default_state={"axis": "x", "large": "false"})
        shaped(name, name, 1, ["CS", "SB"], {"S": "create:iron_sheet", "C": f"minecraft:{color}_dye", "B": "minecraft:barrel"}, "create:iron_sheet", "decorations")
        shapeless(f"{name}_from_dyeing_vaults", name, 1, [f"minecraft:{color}_dye", "create:item_vault"], "create:item_vault", "decorations")


# Copy all base parent models from Create Deco
for part in ("post", "side", "side_alt", "noside", "noside_alt"):
    own_model(f"block/connected_glass_pane/{part}")
for mname in (
    "block/ladder", "block/cage_lamp", "item/pane", "block/train_hull", "block/chainlink_fence_side",
    "block/catwalk_top", "block/catwalk_support", "block/catwalk_rail",
    "block/catwalk_stairs", "block/catwalk_stairs_rail_left", "block/catwalk_stairs_rail_right",
    "block/support", "block/support_wedge", "block/support_wedge_horizontal",
    "block/axis_pipe", "block/dyed_placard", "block/shipping_container",
    *[f"block/layers_bottom_top_{i}" for i in range(1, 9)],
):
    own_model(mname)
own_model("block/decal", fix_decal=True)

for metal, (ingot, in_tags) in METALS.items():
    m, plate = metal.lower().replace(" ", "_"), f"#c:plates/{in_tags}"
    bars(metal, m, ingot, plate)
    if metal not in ("Andesite", "Copper", "Brass"): ladder(metal, m, ingot)
    if metal == "Copper": door(metal, m, True, "minecraft:copper_door")
    elif metal != "Iron":
        door(metal, m, False, ingot)
        door(metal, m, True, full(f"{m}_door"))
        trapdoor(metal, m, ingot)
    window(metal, m, f"#c:ingots/{in_tags}")
    sheet_metal(metal, m, plate)
    hull(metal, m, plate, f"#c:storage_blocks/{in_tags}")
    mesh_fence(metal, m, ingot, plate)
    catwalks(metal, m, ingot, plate)
    for color in LIGHTS: lamp(metal, m, color, plate, ingot if metal == "Andesite" else f"#c:nuggets/{in_tags}")

decals()
coins()
placards()
shipping_containers()

write(f"assets/{NS}/atlases/deco_ctm.json", {"sources": [{"type": "minecraft:unstitch", "resource": full(sheet) + "_connected", "divisor_x": 2, "divisor_y": 2,
    "regions": [{"sprite": f"{NS}:{short(sheet)}/{t}", "x": t % 2, "y": t // 2, "width": 1, "height": 1} for t in range(4)]} for sheet in SHEETS]})

for path, names in TAGS.items():
    file = f"data/{path}.json"
    j = load(file) if os.path.exists(file) else {"values": []}
    have = {v if isinstance(v, str) else v["id"] for v in j["values"]}
    new = [n for n in dict.fromkeys(names) if n not in have]
    if new:
        j["values"] += new
        write(file, j)

for name, title, icon in (("bricks", "Create Deco Bricks", "blue_bricks"), ("props", "Create Deco Props", "green_brass_lamp")):
    write(f"data/{NS}/horizon/creative_tab/{NS}_{name}.json", {"title": title, "icon": full(icon), "items": TABS[name]})

write(f"assets/{NS}/lang/en_us.json", dict(sorted(LANG.items())))
for lang in ("en_gb", "es_mx", "ja_jp", "ru_ru", "zh_cn"):
    file = f"{RES}/assets/{NS}/lang/{lang}.json"
    if not os.path.exists(file): file = f"{SRC}/common/src/main/resources/assets/{NS}/lang/{lang}.json"
    if os.path.exists(file):
        texts = {k: v for k, v in load(file).items() if k in LANG}
        if texts: write(f"assets/{NS}/lang/{lang}.json", texts)
shutil.copyfile(f"{SRC}/LICENSE", "LICENSE-create-deco.txt")
print(sum(k.startswith("block.") for k in LANG), "blocks,", sum(k.startswith("item.") for k in LANG), "items")

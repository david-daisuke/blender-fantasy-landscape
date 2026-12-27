# ==============================================================================
# 01_build_scene.py
# 幻想的な風景「浮遊島と光るクリスタルの聖域」をBlender Pythonで自動構築するスクリプト
#
# このスクリプトで行うこと:
#   1. シーンの初期化とレンダリング設定（EEVEE / 1280x720 / 24fps / 20秒 = 480フレーム）
#   2. 工程1: 構図確認用の基本レイアウト配置（浮遊島・水面・カメラ） -> スクショ保存
#   3. 工程2: 詳細オブジェクト配置（巨大クリスタル・周囲の浮遊岩・古代の門・幻想樹・蛍オーブ） -> スクショ保存
#   4. 工程3: マテリアル・発光・星空ワールド・ライティング・コンポジタ設定 -> スクショ保存
#   5. 工程4: 20秒間のシネマティック・カメラ＆オブジェクト浮遊アニメーション設定
#   6. 工程5: 0秒 / 10秒 / 20秒 の代表フレームをレンダリング保存 + .blend ファイル保存
# ==============================================================================

import math
import os
import random
import bpy
import bmesh
from mathutils import Vector, Euler

# ------------------------------------------------------------------------------
# 出力ディレクトリの設定（プロジェクトルート基準の相対パスを絶対パスへ変換）
# ------------------------------------------------------------------------------
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_DIR = os.path.abspath(os.path.join(SCRIPT_DIR, ".."))
SCREENSHOT_DIR = os.path.join(PROJECT_DIR, "screenshots")
OUTPUT_DIR = os.path.join(PROJECT_DIR, "output")

os.makedirs(SCREENSHOT_DIR, exist_ok=True)
os.makedirs(OUTPUT_DIR, exist_ok=True)

# 再現性のあるランダム配置にするためのシード固定
random.seed(42)

# アニメーションの基本パラメータ（24fps × 20秒 = 480フレーム）
FPS = 24
DURATION_SECONDS = 20
TOTAL_FRAMES = FPS * DURATION_SECONDS  # 480


# ==============================================================================
# ユーティリティ関数群
# ==============================================================================

def clear_scene():
    """既存オブジェクト・メッシュ・マテリアル等をすべて削除して真っ新な状態にする"""
    bpy.ops.wm.read_factory_settings(use_empty=True)


def get_or_create_collection(name, parent=None):
    """オブジェクトを整理するためのコレクション（フォルダ）を取得または新規作成する"""
    if name in bpy.data.collections:
        return bpy.data.collections[name]
    col = bpy.data.collections.new(name)
    if parent is None:
        bpy.context.scene.collection.children.link(col)
    else:
        parent.children.link(col)
    return col


def link_to_collection(obj, col):
    """オブジェクトを指定コレクションに移動（他コレクションからは外す）"""
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    col.objects.link(obj)


def set_smooth_shading(obj):
    """ポリゴンを滑らかに描画するようスムースシェーディングを適用する"""
    if obj.type != 'MESH' or not obj.data:
        return
    mesh = obj.data
    values = [True] * len(mesh.polygons)
    if values:
        mesh.polygons.foreach_set("use_smooth", values)
    mesh.update()


def set_flat_shading(obj):
    """クリスタルやローポリ岩などの角張った質感のためフラットシェーディングを適用する"""
    if obj.type != 'MESH' or not obj.data:
        return
    mesh = obj.data
    values = [False] * len(mesh.polygons)
    if values:
        mesh.polygons.foreach_set("use_smooth", values)
    mesh.update()


def configure_render_engine(scene):
    """
    Blenderのバージョン差（4.x / 5.x）を吸収しつつ、高速で美しいEEVEEエンジンを設定する。
    統合GPU環境でも20秒（480フレーム）が現実的な時間でレンダリングできるよう最適化。
    """
    engine_enum = scene.bl_rna.properties['render'].fixed_type.properties['engine'].enum_items
    available = [item.identifier for item in engine_enum]
    print(f"[INFO] Available render engines: {available}")

    if 'BLENDER_EEVEE_NEXT' in available:
        scene.render.engine = 'BLENDER_EEVEE_NEXT'
    elif 'BLENDER_EEVEE' in available:
        scene.render.engine = 'BLENDER_EEVEE'
    else:
        scene.render.engine = available[0]

    print(f"[INFO] Selected render engine: {scene.render.engine}")

    # 解像度・フレームレート・フレーム範囲の設定
    scene.render.resolution_x = 1280
    scene.render.resolution_y = 720
    scene.render.resolution_percentage = 100
    scene.render.fps = FPS
    scene.frame_start = 1
    scene.frame_end = TOTAL_FRAMES

    # サンプル数は画質と速度のバランスを取った値（静止画スクショ時は一時的に上げる）
    if hasattr(scene, "eevee"):
        if hasattr(scene.eevee, "taa_render_samples"):
            scene.eevee.taa_render_samples = 32
        if hasattr(scene.eevee, "use_bloom"):
            scene.eevee.use_bloom = True
        if hasattr(scene.eevee, "bloom_intensity"):
            scene.eevee.bloom_intensity = 0.08
        if hasattr(scene.eevee, "use_ssr"):
            scene.eevee.use_ssr = True
        if hasattr(scene.eevee, "use_gtao"):
            scene.eevee.use_gtao = True

    # 色管理: 映画的な明暗の階調になる AgX（非対応なら Filmic）を選択
    try:
        scene.view_settings.view_transform = 'AgX'
    except Exception:
        try:
            scene.view_settings.view_transform = 'Filmic'
        except Exception:
            pass
    scene.view_settings.exposure = 0.15


def set_principled_input(bsdf, names, value):
    """Principled BSDF の入力ソケット名（Blenderバージョン差対応）に安全に値を代入する"""
    for name in names:
        if name in bsdf.inputs:
            bsdf.inputs[name].default_value = value
            return True
    return False


def make_material(name, base_color=(0.5, 0.5, 0.5, 1.0), metallic=0.0, roughness=0.5,
                  emission_color=None, emission_strength=0.0, transmission=0.0, ior=1.45):
    """ノードベースの Principled BSDF マテリアルを手軽に生成するヘルパー関数"""
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    if bsdf is None:
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    set_principled_input(bsdf, ["Base Color"], base_color)
    set_principled_input(bsdf, ["Metallic"], metallic)
    set_principled_input(bsdf, ["Roughness"], roughness)
    set_principled_input(bsdf, ["IOR"], ior)
    if emission_color is not None and emission_strength > 0.0:
        set_principled_input(bsdf, ["Emission Color", "Emission"], emission_color)
        set_principled_input(bsdf, ["Emission Strength"], emission_strength)
    if transmission > 0.0:
        set_principled_input(bsdf, ["Transmission Weight", "Transmission"], transmission)
    return mat


def save_still_render(scene, filepath, samples=32):
    """現在のフレームを静止画PNGとしてレンダリング保存する（工程スクショ用）"""
    prev_format = scene.render.image_settings.file_format
    prev_media_type = getattr(scene.render.image_settings, "media_type", None)
    prev_samples = getattr(scene.eevee, "taa_render_samples", 32) if hasattr(scene, "eevee") else 32

    if prev_media_type is not None:
        try:
            scene.render.image_settings.media_type = 'IMAGE'
        except Exception:
            pass
    scene.render.image_settings.file_format = 'PNG'
    if hasattr(scene, "eevee") and hasattr(scene.eevee, "taa_render_samples"):
        scene.eevee.taa_render_samples = samples

    scene.render.filepath = filepath
    bpy.ops.render.render(write_still=True)
    print(f"[SAVED] {filepath}")

    # 設定を元に戻す
    if prev_media_type is not None:
        try:
            scene.render.image_settings.media_type = prev_media_type
        except Exception:
            pass
    scene.render.image_settings.file_format = prev_format
    if hasattr(scene, "eevee") and hasattr(scene.eevee, "taa_render_samples"):
        scene.eevee.taa_render_samples = prev_samples


# ==============================================================================
# 3Dモデリング関数群（すべてプロシージャルにPythonで生成）
# ==============================================================================

def create_floating_island(name, location, radius=6.0, depth=7.0, seed=1, col=None):
    """
    逆円錐形の岩盤と少し凹凸のある草原の天面を持つ「浮遊島」を bmesh で生成する。
    """
    rng = random.Random(seed)
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()

    segments = 24
    rings = 7
    ring_verts = []

    # 天面中心の頂点
    top_center = bm.verts.new((0.0, 0.0, 0.55 + rng.uniform(-0.1, 0.15)))

    # 側面から底に向かって少しずつ細くすぼまるリングを生成
    for r in range(rings):
        t = r / (rings - 1)  # 0.0 (上端) -> 1.0 (先端近く)
        ring_radius = radius * (1.0 - t ** 1.35)
        if r == rings - 1:
            ring_radius *= 0.18
        z_base = 0.0 - (t ** 1.15) * depth

        verts = []
        for s in range(segments):
            angle = (s / segments) * 2.0 * math.pi
            # 有機的な岩の輪郭になるよう角度ベース＋ランダムの揺らぎを加える
            noise = 0.85 + 0.25 * math.sin(angle * 3.0 + seed) + 0.12 * math.cos(angle * 5.0 - seed * 2)
            noise += rng.uniform(-0.12, 0.12)
            rad = max(0.25, ring_radius * noise)
            z = z_base + rng.uniform(-0.35, 0.35) * (0.3 + t)
            if r == 0:
                z = 0.18 + 0.22 * math.sin(angle * 2.0 + seed)
            verts.append(bm.verts.new((math.cos(angle) * rad, math.sin(angle) * rad, z)))
        ring_verts.append(verts)

    # 天面の扇形ポリゴンを作成
    for s in range(segments):
        s_next = (s + 1) % segments
        bm.faces.new((top_center, ring_verts[0][s], ring_verts[0][s_next]))

    # 側面の四角形ポリゴンを作成
    for r in range(rings - 1):
        for s in range(segments):
            s_next = (s + 1) % segments
            v1 = ring_verts[r][s]
            v2 = ring_verts[r][s_next]
            v3 = ring_verts[r + 1][s_next]
            v4 = ring_verts[r + 1][s]
            bm.faces.new((v1, v4, v3, v2))

    # 底面の尖端を閉じる
    bottom_tip = bm.verts.new((rng.uniform(-0.4, 0.4), rng.uniform(-0.4, 0.4), -depth - 0.9))
    last_ring = ring_verts[-1]
    for s in range(segments):
        s_next = (s + 1) % segments
        bm.faces.new((last_ring[s], bottom_tip, last_ring[s_next]))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    obj.location = location
    set_flat_shading(obj)
    if col:
        col.objects.link(obj)
    return obj


def create_crystal(name, location, height=3.0, radius=0.45, sides=6, rotation=(0, 0, 0), col=None):
    """尖った六角柱ベースの「光るクリスタル」を bmesh で生成する"""
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()

    base_verts = []
    mid_verts = []
    for i in range(sides):
        angle = (i / sides) * 2.0 * math.pi
        r_jitter = radius * random.uniform(0.85, 1.15)
        base_verts.append(bm.verts.new((math.cos(angle) * r_jitter, math.sin(angle) * r_jitter, 0.0)))
        mid_r = r_jitter * random.uniform(0.75, 1.05)
        mid_z = height * random.uniform(0.68, 0.80)
        mid_verts.append(bm.verts.new((math.cos(angle) * mid_r, math.sin(angle) * mid_r, mid_z)))

    tip = bm.verts.new((random.uniform(-0.08, 0.08), random.uniform(-0.08, 0.08), height))
    bottom = bm.verts.new((0.0, 0.0, -0.3))

    for i in range(sides):
        n = (i + 1) % sides
        bm.faces.new((base_verts[i], base_verts[n], mid_verts[n], mid_verts[i]))
        bm.faces.new((mid_verts[i], mid_verts[n], tip))
        bm.faces.new((base_verts[n], base_verts[i], bottom))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    obj.location = location
    obj.rotation_euler = rotation
    set_flat_shading(obj)
    if col:
        col.objects.link(obj)
    return obj


def create_ancient_arch(name, location, scale=1.0, col=None):
    """幻想世界の象徴となる「古代の石門（ゲート）」を複数のパーツを組み合わせて作成する"""
    parent = bpy.data.objects.new(name, None)
    parent.location = location
    if col:
        col.objects.link(parent)

    parts = []
    # 左右の柱
    for side in (-1, 1):
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(side * 2.2 * scale, 0.0, 2.4 * scale))
        pillar = bpy.context.active_object
        pillar.name = f"{name}_Pillar_{'L' if side < 0 else 'R'}"
        pillar.scale = (0.55 * scale, 0.55 * scale, 4.8 * scale)
        pillar.rotation_euler = (0.0, side * -0.05, 0.0)
        parts.append(pillar)

        # 柱の土台
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(side * 2.2 * scale, 0.0, 0.28 * scale))
        base = bpy.context.active_object
        base.name = f"{name}_Base_{'L' if side < 0 else 'R'}"
        base.scale = (0.95 * scale, 0.95 * scale, 0.56 * scale)
        parts.append(base)

    # 上部の横梁（少し反り返った鳥居風のシルエット）
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, 0.0, 4.95 * scale))
    lintel = bpy.context.active_object
    lintel.name = f"{name}_Lintel_Top"
    lintel.scale = (6.8 * scale, 0.78 * scale, 0.52 * scale)
    parts.append(lintel)

    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, 0.0, 4.1 * scale))
    sub_lintel = bpy.context.active_object
    sub_lintel.name = f"{name}_Lintel_Sub"
    sub_lintel.scale = (5.4 * scale, 0.45 * scale, 0.34 * scale)
    parts.append(sub_lintel)

    # 門の中に浮かぶ神秘的な光のリング
    bpy.ops.mesh.primitive_torus_add(
        major_radius=1.35 * scale,
        minor_radius=0.07 * scale,
        major_segments=48,
        minor_segments=12,
        location=(0.0, 0.0, 2.55 * scale),
        rotation=(math.pi / 2.0, 0.0, 0.0),
    )
    ring = bpy.context.active_object
    ring.name = f"{name}_PortalRing"
    set_smooth_shading(ring)
    parts.append(ring)

    for p in parts:
        p.parent = parent
        if col:
            link_to_collection(p, col)

    return parent, parts, ring


def create_fantasy_tree(name, location, scale=1.0, col=None):
    """幹と複数の光る葉の塊（ローポリ多面体）で構成された幻想的な樹木を作成する"""
    parent = bpy.data.objects.new(name, None)
    parent.location = location
    if col:
        col.objects.link(parent)

    # 幹
    bpy.ops.mesh.primitive_cone_add(
        vertices=7,
        radius1=0.22 * scale,
        radius2=0.07 * scale,
        depth=2.2 * scale,
        location=(0.0, 0.0, 1.1 * scale),
    )
    trunk = bpy.context.active_object
    trunk.name = f"{name}_Trunk"
    set_flat_shading(trunk)
    trunk.parent = parent
    if col:
        link_to_collection(trunk, col)

    # 葉のキャノピー（幻想的なブルー〜パープル系の結晶樹冠）
    canopies = []
    offsets = [
        (0.0, 0.0, 2.5 * scale, 1.05 * scale),
        (0.55 * scale, 0.35 * scale, 2.05 * scale, 0.72 * scale),
        (-0.5 * scale, -0.25 * scale, 2.2 * scale, 0.68 * scale),
    ]
    for idx, (ox, oy, oz, rad) in enumerate(offsets):
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=rad, location=(ox, oy, oz))
        leaf = bpy.context.active_object
        leaf.name = f"{name}_Leaf_{idx}"
        leaf.scale = (1.0, 1.0, 0.72)
        set_flat_shading(leaf)
        leaf.parent = parent
        if col:
            link_to_collection(leaf, col)
        canopies.append(leaf)

    return parent, trunk, canopies


def create_star_field(count=260, radius_min=55.0, radius_max=95.0, col=None):
    """夜空全体に瞬く無数の星を球体メッシュとして配置する"""
    stars = []
    for i in range(count):
        theta = random.uniform(0.0, 2.0 * math.pi)
        # 地平線より上（仰角 5度〜85度）に多く分布させる
        phi = random.uniform(math.radians(5), math.radians(82))
        r = random.uniform(radius_min, radius_max)
        x = r * math.cos(phi) * math.cos(theta)
        y = r * math.cos(phi) * math.sin(theta)
        z = r * math.sin(phi) + 4.0

        size = random.uniform(0.08, 0.24)
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=size, location=(x, y, z))
        star = bpy.context.active_object
        star.name = f"Star_{i:03d}"
        if col:
            link_to_collection(star, col)
        stars.append(star)
    return stars


def create_fireflies(count=55, col=None):
    """浮遊島の周囲をゆっくり漂う「光るホタル / マナ・オーブ」を作成する"""
    orbs = []
    for i in range(count):
        angle = random.uniform(0.0, 2.0 * math.pi)
        dist = random.uniform(1.8, 13.5)
        z = random.uniform(-1.5, 9.5)
        x = math.cos(angle) * dist
        y = math.sin(angle) * dist
        size = random.uniform(0.05, 0.13)

        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=size, location=(x, y, z))
        orb = bpy.context.active_object
        orb.name = f"Firefly_{i:03d}"
        set_smooth_shading(orb)
        if col:
            link_to_collection(orb, col)
        orbs.append((orb, (x, y, z), random.uniform(0.0, 2.0 * math.pi), random.uniform(0.5, 1.4)))
    return orbs


# ==============================================================================
# ワールド・ライティング・コンポジタ設定
# ==============================================================================

def setup_world_twilight(scene):
    """
    深い藍色の宇宙から、地平線に向かってシアン・マゼンタに溶け込む
    幻想的なトワイライト夜空シェーダーをノードで組む。
    """
    world = bpy.data.worlds.new("FantasyTwilightWorld")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()

    tex_coord = nt.nodes.new("ShaderNodeTexCoord")
    mapping = nt.nodes.new("ShaderNodeMapping")
    sep_xyz = nt.nodes.new("ShaderNodeSeparateXYZ")
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    bg = nt.nodes.new("ShaderNodeBackground")
    output = nt.nodes.new("ShaderNodeOutputWorld")

    # グラデーションの色設定（下: 濃い紫紺 -> 地平線: 淡いマゼンタ&シアン -> 天頂: 深い夜空）
    elems = ramp.color_ramp.elements
    elems[0].position = 0.00
    elems[0].color = (0.02, 0.015, 0.06, 1.0)
    elems[1].position = 0.18
    elems[1].color = (0.14, 0.06, 0.24, 1.0)
    e2 = ramp.color_ramp.elements.new(0.32)
    e2.color = (0.05, 0.14, 0.30, 1.0)
    e3 = ramp.color_ramp.elements.new(0.65)
    e3.color = (0.008, 0.018, 0.055, 1.0)

    bg.inputs["Strength"].default_value = 1.15

    nt.links.new(tex_coord.outputs["Generated"], mapping.inputs["Vector"])
    nt.links.new(mapping.outputs["Vector"], sep_xyz.inputs["Vector"])
    nt.links.new(sep_xyz.outputs["Z"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bg.inputs["Color"])
    nt.links.new(bg.outputs["Background"], output.inputs["Surface"])


def setup_lights(col):
    """主光源（月光）、クリスタルの反射光、温かいアクセントライトを配置する"""
    # 1. 月光（冷たい青白いサンライト）
    moon_data = bpy.data.lights.new("MoonLight", type='SUN')
    moon_data.energy = 1.8
    moon_data.color = (0.65, 0.80, 1.0)
    moon_obj = bpy.data.objects.new("MoonLight", moon_data)
    moon_obj.rotation_euler = (math.radians(52), math.radians(15), math.radians(-35))
    col.objects.link(moon_obj)

    # 2. 中央クリスタルの強烈なシアン発光ポイントライト
    crys_data = bpy.data.lights.new("CrystalCoreLight", type='POINT')
    crys_data.energy = 1800.0
    crys_data.color = (0.20, 0.90, 1.0)
    crys_data.shadow_soft_size = 1.5
    crys_obj = bpy.data.objects.new("CrystalCoreLight", crys_data)
    crys_obj.location = (0.0, 0.5, 4.2)
    col.objects.link(crys_obj)

    # 3. ゲート付近の幻想的なマゼンタ・ピンクの補助光
    portal_data = bpy.data.lights.new("PortalGlowLight", type='POINT')
    portal_data.energy = 900.0
    portal_data.color = (0.95, 0.32, 0.88)
    portal_data.shadow_soft_size = 1.2
    portal_obj = bpy.data.objects.new("PortalGlowLight", portal_data)
    portal_obj.location = (0.0, -2.2, 3.0)
    col.objects.link(portal_obj)

    # 4. 下から照り返す淡い紫の光（浮遊島の立体感を際立たせる）
    rim_data = bpy.data.lights.new("UnderRimLight", type='AREA')
    rim_data.energy = 2600.0
    rim_data.color = (0.48, 0.30, 1.0)
    rim_data.size = 18.0
    rim_obj = bpy.data.objects.new("UnderRimLight", rim_data)
    rim_obj.location = (0.0, 0.0, -9.2)
    rim_obj.rotation_euler = (math.pi, 0.0, 0.0)
    col.objects.link(rim_obj)

    # 5. 背面からも柔らかいシアンブルーの補助光を当て、カメラ旋回時の裏側の黒潰れを防ぐ
    back_data = bpy.data.lights.new("BackFillLight", type='AREA')
    back_data.energy = 1600.0
    back_data.color = (0.30, 0.65, 1.0)
    back_data.size = 16.0
    back_obj = bpy.data.objects.new("BackFillLight", back_data)
    back_obj.location = (6.0, 18.0, 3.0)
    back_obj.rotation_euler = (math.radians(-78), 0.0, math.radians(160))
    col.objects.link(back_obj)

    return crys_data, portal_data


def setup_compositor_glow(scene):
    """
    クリスタルや星に柔らかい光の滲み（Bloom / Fog Glow）を加えるコンポジタ設定。
    Blender 5.x の CompositorNodeTree（scene.compositing_node_group）と
    Blender 4.x の scene.node_tree の両方に自動対応する。
    """
    try:
        if hasattr(scene, "compositing_node_group") and not hasattr(scene, "node_tree"):
            ng = bpy.data.node_groups.new("FantasyCompositor", "CompositorNodeTree")
            scene.compositing_node_group = ng
            ng.interface.new_socket(name="Image", in_out='OUTPUT', socket_type='NodeSocketColor')

            rl = ng.nodes.new("CompositorNodeRLayers")
            glare = ng.nodes.new("CompositorNodeGlare")
            out = ng.nodes.new("NodeGroupOutput")

            # Blender 5.x では Glare のパラメータがソケット入力になっている
            if "Type" in glare.inputs:
                try:
                    glare.inputs["Type"].default_value = 'Bloom'
                except Exception:
                    try:
                        glare.inputs["Type"].default_value = 'Fog Glow'
                    except Exception:
                        pass
            if "Quality" in glare.inputs:
                try:
                    glare.inputs["Quality"].default_value = 'Medium'
                except Exception:
                    pass
            if "Threshold" in glare.inputs:
                glare.inputs["Threshold"].default_value = 0.75
            if "Strength" in glare.inputs:
                glare.inputs["Strength"].default_value = 0.65
            if "Size" in glare.inputs:
                glare.inputs["Size"].default_value = 0.72
            if "Saturation" in glare.inputs:
                glare.inputs["Saturation"].default_value = 1.25

            ng.links.new(rl.outputs["Image"], glare.inputs["Image"])
            ng.links.new(glare.outputs["Image"], out.inputs["Image"])
            print("[INFO] Blender 5.x CompositorNodeTree Bloom enabled.")
            return

        # Blender 4.x 互換フォールバック
        scene.use_nodes = True
        tree = getattr(scene, "node_tree", None)
        if tree is None:
            return
        tree.nodes.clear()
        rl = tree.nodes.new("CompositorNodeRLayers")
        glare = tree.nodes.new("CompositorNodeGlare")
        glare.glare_type = 'FOG_GLOW'
        glare.quality = 'MEDIUM'
        glare.threshold = 0.75
        glare.size = 7
        if hasattr(glare, "mix"):
            glare.mix = -0.35
        comp = tree.nodes.new("CompositorNodeComposite")
        tree.links.new(rl.outputs["Image"], glare.inputs["Image"])
        tree.links.new(glare.outputs["Image"], comp.inputs["Image"])
        print("[INFO] Legacy Compositor FOG_GLOW enabled.")
    except Exception as exc:
        print(f"[WARN] Compositor setup skipped: {exc}")


# ==============================================================================
# アニメーション設定（20秒 = 480フレーム）
# ==============================================================================

def setup_camera_and_animation(scene, main_island, sat_islands, portal_ring, fireflies,
                               crys_light, portal_light, col):
    """
    20秒かけて浮遊島の周囲をゆっくり旋回＆上昇降下するシネマティックカメラと、
    浮遊島・リング・蛍オーブ・光の脈動アニメーションをキーフレーム登録する。
    """
    # カメラが常に見つめるターゲット（エンプティ）
    target = bpy.data.objects.new("CameraTarget", None)
    target.location = (0.0, 0.0, 2.6)
    col.objects.link(target)

    cam_data = bpy.data.cameras.new("MainCamera")
    cam_data.lens = 28.0
    cam_data.clip_end = 600.0
    cam_obj = bpy.data.objects.new("MainCamera", cam_data)
    col.objects.link(cam_obj)
    scene.camera = cam_obj

    # Track To コンストレイントでカメラが常に中央の聖域を捉え続けるようにする
    track = cam_obj.constraints.new(type='TRACK_TO')
    track.target = target
    track.track_axis = 'TRACK_NEGATIVE_Z'
    track.up_axis = 'UP_Y'

    # 1) カメラの20秒オービット軌道（約220度旋回しながら美しく距離と高さが変化）
    num_keys = 17  # 30フレームごと + 最終フレーム
    for i in range(num_keys):
        frame = int(1 + (TOTAL_FRAMES - 1) * (i / (num_keys - 1)))
        t = i / (num_keys - 1)  # 0.0 -> 1.0
        angle = math.radians(-115.0 + 230.0 * t)
        dist = 20.5 - 3.8 * math.sin(t * math.pi)
        height = 5.2 + 3.2 * math.sin(t * math.pi * 1.15) - 0.8 * math.cos(t * math.pi * 2.0)

        cam_obj.location = (math.cos(angle) * dist, math.sin(angle) * dist, height)
        cam_obj.keyframe_insert(data_path="location", frame=frame)

        # ターゲット位置もほんの少し上下させて呼吸感のあるカメラワークにする
        target.location = (0.0, 0.0, 2.5 + 0.55 * math.sin(t * math.pi))
        target.keyframe_insert(data_path="location", frame=frame)

    # 2) 中央の浮遊島のゆっくりとした上下浮遊
    for frame, z_off in [(1, 0.0), (120, 0.35), (240, -0.15), (360, 0.30), (TOTAL_FRAMES, 0.0)]:
        main_island.location.z = 2.0 + z_off
        main_island.keyframe_insert(data_path="location", frame=frame)

    # 3) 周囲の衛星浮遊島の非同期な上下浮遊
    for idx, (isl, base_loc) in enumerate(sat_islands):
        phase = idx * 1.3
        for k in range(9):
            frame = int(1 + (TOTAL_FRAMES - 1) * (k / 8.0))
            t = k / 8.0
            isl.location.z = base_loc[2] + 0.65 * math.sin(t * 2.0 * math.pi + phase)
            isl.keyframe_insert(data_path="location", frame=frame)

    # 4) 門の中の光のリングが20秒間で滑らかに回転
    portal_ring.rotation_euler = (math.pi / 2.0, 0.0, 0.0)
    portal_ring.keyframe_insert(data_path="rotation_euler", frame=1)
    portal_ring.rotation_euler = (math.pi / 2.0, 2.0 * math.pi, math.pi)
    portal_ring.keyframe_insert(data_path="rotation_euler", frame=TOTAL_FRAMES)

    # 5) 蛍オーブの優雅な漂い
    for orb, (bx, by, bz), phase, speed in fireflies:
        for k in range(9):
            frame = int(1 + (TOTAL_FRAMES - 1) * (k / 8.0))
            t = k / 8.0
            orb.location = (
                bx + 0.65 * math.sin(t * 2.0 * math.pi * speed + phase),
                by + 0.65 * math.cos(t * 2.0 * math.pi * speed + phase * 1.3),
                bz + 0.85 * math.sin(t * 4.0 * math.pi + phase),
            )
            orb.keyframe_insert(data_path="location", frame=frame)

    # 6) クリスタルと門の光の呼吸（脈動）
    for k in range(9):
        frame = int(1 + (TOTAL_FRAMES - 1) * (k / 8.0))
        t = k / 8.0
        crys_light.energy = 1650.0 + 480.0 * math.sin(t * 6.0 * math.pi)
        crys_light.keyframe_insert(data_path="energy", frame=frame)
        portal_light.energy = 850.0 + 300.0 * math.cos(t * 4.0 * math.pi)
        portal_light.keyframe_insert(data_path="energy", frame=frame)

    return cam_obj


# ==============================================================================
# メイン処理
# ==============================================================================

def main():
    print("=== 幻想的な風景シーン構築スタート ===")
    clear_scene()
    scene = bpy.context.scene
    configure_render_engine(scene)

    # コレクションでオブジェクトを綺麗に整理
    col_env = get_or_create_collection("01_Environment")
    col_props = get_or_create_collection("02_Props")
    col_fx = get_or_create_collection("03_FX_Stars_Fireflies")
    col_lights = get_or_create_collection("04_Lights_Camera")

    # 仮カメラ（工程スクショ1〜3用）: ゲートの上端まで余裕を持って収まる構図
    preview_cam_data = bpy.data.cameras.new("PreviewCamera")
    preview_cam_data.lens = 28.0
    preview_cam_data.clip_end = 600.0
    preview_cam = bpy.data.objects.new("PreviewCamera", preview_cam_data)
    preview_cam.location = (-9.5, -22.5, 6.8)
    preview_cam.rotation_euler = (math.radians(78), 0.0, math.radians(-23))
    col_lights.objects.link(preview_cam)
    scene.camera = preview_cam

    # --------------------------------------------------------------------------
    # 【工程1】基本レイアウト（ブロッキング）：浮遊島と鏡のような水面
    # --------------------------------------------------------------------------
    print("--- [工程1] ブロッキング（基本レイアウト） ---")
    main_island = create_floating_island("MainIsland", (0.0, 0.0, 2.0), radius=6.4, depth=7.5, seed=11, col=col_env)

    # 周囲に浮かぶ小さな島々
    sat_specs = [
        ("Island_West", (-11.5, 3.2, 3.8), 2.7, 3.8, 22),
        ("Island_East", (11.2, 4.5, 2.9), 2.4, 3.4, 33),
        ("Island_North", (1.2, 13.5, 5.4), 3.1, 4.5, 44),
        ("Island_FarLeft", (-15.0, -5.5, 6.0), 1.9, 2.9, 55),
        ("Island_FarRight", (13.8, -4.0, 5.2), 1.8, 2.7, 66),
    ]
    sat_islands = []
    for name, loc, rad, dep, seed in sat_specs:
        isl = create_floating_island(name, loc, radius=rad, depth=dep, seed=seed, col=col_env)
        sat_islands.append((isl, loc))

    # 眼下に広がる鏡のような幻想湖面（端が見えないほど広い円形にして地平線をシームレスに）
    bpy.ops.mesh.primitive_circle_add(vertices=64, radius=420.0, fill_type='NGON', location=(0.0, 0.0, -7.2))
    water = bpy.context.active_object
    water.name = "MirrorLake"
    link_to_collection(water, col_env)

    # ブロッキング確認用のシンプルな環境光とスクショ保存
    blocking_world = bpy.data.worlds.new("BlockingWorld")
    scene.world = blocking_world
    blocking_world.use_nodes = True
    bg_node = blocking_world.node_tree.nodes.get("Background")
    if bg_node:
        bg_node.inputs["Color"].default_value = (0.16, 0.18, 0.24, 1.0)
        bg_node.inputs["Strength"].default_value = 0.9

    temp_sun_data = bpy.data.lights.new("TempSun", type='SUN')
    temp_sun_data.energy = 2.5
    temp_sun = bpy.data.objects.new("TempSun", temp_sun_data)
    temp_sun.rotation_euler = (math.radians(48), 0.0, math.radians(-30))
    col_lights.objects.link(temp_sun)

    save_still_render(scene, os.path.join(SCREENSHOT_DIR, "01_blocking.png"), samples=16)

    # --------------------------------------------------------------------------
    # 【工程2】ディテール配置：古代の石門、クリスタル群、幻想樹、満天の星、蛍オーブ
    # --------------------------------------------------------------------------
    print("--- [工程2] ディテールオブジェクト配置 ---")
    arch_parent, arch_parts, portal_ring = create_ancient_arch("AncientGate", (0.0, -2.0, 0.35), scale=1.0, col=col_props)
    arch_parent.parent = main_island

    # 中央の巨大メインクリスタル + 周囲のクラスター
    crystal_cyan_objs = []
    crystal_magenta_objs = []
    main_crys = create_crystal("MainCrystal", (0.0, 1.6, 0.30), height=5.8, radius=0.95, sides=6,
                               rotation=(math.radians(4), math.radians(-5), 0.0), col=col_props)
    main_crys.parent = main_island
    crystal_cyan_objs.append(main_crys)

    sub_crystal_specs = [
        (1.35, 1.1, 0.2, 3.1, 0.48, (0.18, 0.22, 0.4), "cyan"),
        (-1.4, 1.35, 0.2, 2.7, 0.42, (-0.15, -0.25, 0.9), "magenta"),
        (0.75, 2.55, 0.2, 2.2, 0.35, (0.28, -0.1, 1.4), "magenta"),
        (-0.85, 2.4, 0.2, 2.5, 0.38, (-0.22, 0.16, 2.1), "cyan"),
        (3.6, 0.8, 0.15, 2.3, 0.36, (0.12, 0.32, 0.3), "cyan"),
        (-3.9, 0.4, 0.15, 2.0, 0.34, (-0.1, -0.28, 1.1), "magenta"),
        (2.8, -2.4, 0.15, 1.6, 0.28, (0.15, -0.2, 0.7), "cyan"),
        (-3.1, -2.1, 0.15, 1.8, 0.30, (-0.18, 0.2, 1.7), "magenta"),
    ]
    for idx, (cx, cy, cz, ch, cr, crot, ctype) in enumerate(sub_crystal_specs):
        c_obj = create_crystal(f"Crystal_{idx:02d}", (cx, cy, cz), height=ch, radius=cr, sides=6,
                               rotation=crot, col=col_props)
        c_obj.parent = main_island
        if ctype == "cyan":
            crystal_cyan_objs.append(c_obj)
        else:
            crystal_magenta_objs.append(c_obj)

    # 衛星島の上にも小さな光るクリスタルを生やす
    for idx, (isl, _) in enumerate(sat_islands):
        c_obj = create_crystal(f"SatCrystal_{idx:02d}", (0.0, 0.0, 0.25), height=2.2 + (idx % 2) * 0.8,
                               radius=0.38, sides=6, rotation=(0.1, -0.12, idx * 0.8), col=col_props)
        c_obj.parent = isl
        if idx % 2 == 0:
            crystal_cyan_objs.append(c_obj)
        else:
            crystal_magenta_objs.append(c_obj)

    # 幻想的な発光樹を中央島と衛星島に配置
    tree_trunks = []
    tree_leaves = []
    tree_specs = [
        (main_island, (-4.2, 2.2, 0.25), 0.95),
        (main_island, (4.3, 2.0, 0.25), 0.88),
        (main_island, (-4.4, -0.8, 0.22), 0.72),
        (sat_islands[0][0], (-0.9, 0.6, 0.22), 0.82),
        (sat_islands[1][0], (0.8, -0.5, 0.22), 0.78),
        (sat_islands[2][0], (-1.1, 0.7, 0.25), 0.95),
    ]
    for idx, (parent_isl, loc, sc) in enumerate(tree_specs):
        t_parent, trunk, leaves = create_fantasy_tree(f"FantasyTree_{idx:02d}", loc, scale=sc, col=col_props)
        t_parent.parent = parent_isl
        tree_trunks.append(trunk)
        tree_leaves.extend(leaves)

    # 満天の星とホタルオーブ
    stars = create_star_field(count=260, col=col_fx)
    fireflies = create_fireflies(count=55, col=col_fx)

    save_still_render(scene, os.path.join(SCREENSHOT_DIR, "02_environment_and_props.png"), samples=16)

    # --------------------------------------------------------------------------
    # 【工程3】マテリアル・星空シェーダー・ライティング・グレア演出
    # --------------------------------------------------------------------------
    print("--- [工程3] マテリアル＆ライティング適用 ---")
    # 仮ライトと仮カメラを削除して本番の幻想ワールドへ切り替え
    bpy.data.objects.remove(temp_sun, do_unlink=True)

    mat_rock = make_material("IslandRock", base_color=(0.11, 0.13, 0.22, 1.0), roughness=0.78)
    mat_water = make_material("MirrorWater", base_color=(0.02, 0.06, 0.16, 1.0), metallic=0.88, roughness=0.05)

    # 水面に細かな波紋（プロシージャルノイズ＋Bump）を加えて光の反射を揺らす
    w_nt = mat_water.node_tree
    w_bsdf = w_nt.nodes.get("Principled BSDF")
    if w_bsdf and "Normal" in w_bsdf.inputs:
        w_coord = w_nt.nodes.new("ShaderNodeTexCoord")
        w_noise = w_nt.nodes.new("ShaderNodeTexNoise")
        w_noise.inputs["Scale"].default_value = 38.0
        w_noise.inputs["Detail"].default_value = 4.0
        w_bump = w_nt.nodes.new("ShaderNodeBump")
        w_bump.inputs["Strength"].default_value = 0.08
        w_bump.inputs["Distance"].default_value = 0.05
        w_nt.links.new(w_coord.outputs["Object"], w_noise.inputs["Vector"])
        w_nt.links.new(w_noise.outputs["Fac"], w_bump.inputs["Height"])
        w_nt.links.new(w_bump.outputs["Normal"], w_bsdf.inputs["Normal"])

    mat_stone_gate = make_material("AncientStone", base_color=(0.17, 0.18, 0.27, 1.0), roughness=0.62, metallic=0.14)
    # 発光強度を抑えつつ彩度を濃くすることで、AgXトーンマップ下でも白飛びせず宝石のように輝く
    mat_portal_ring = make_material("PortalGlow", base_color=(1.0, 0.22, 0.88, 1.0), roughness=0.1,
                                    emission_color=(1.0, 0.14, 0.82, 1.0), emission_strength=4.5)
    mat_crys_cyan = make_material("CrystalCyan", base_color=(0.06, 0.85, 1.0, 1.0), roughness=0.12,
                                  emission_color=(0.02, 0.72, 1.0, 1.0), emission_strength=3.6, transmission=0.28)
    mat_crys_magenta = make_material("CrystalMagenta", base_color=(0.95, 0.14, 0.90, 1.0), roughness=0.12,
                                     emission_color=(0.88, 0.08, 0.80, 1.0), emission_strength=3.4, transmission=0.28)
    mat_trunk = make_material("TreeTrunk", base_color=(0.10, 0.07, 0.15, 1.0), roughness=0.86)
    mat_leaf_glow = make_material("TreeLeafGlow", base_color=(0.10, 0.52, 0.95, 1.0), roughness=0.45,
                                  emission_color=(0.08, 0.38, 1.0, 1.0), emission_strength=1.35)
    mat_star = make_material("StarGlow", base_color=(1.0, 0.98, 0.95, 1.0),
                             emission_color=(0.85, 0.92, 1.0, 1.0), emission_strength=6.5)
    mat_firefly = make_material("FireflyGlow", base_color=(1.0, 0.82, 0.25, 1.0),
                                emission_color=(1.0, 0.70, 0.18, 1.0), emission_strength=6.0)

    # マテリアル割り当て
    main_island.data.materials.append(mat_rock)
    for isl, _ in sat_islands:
        isl.data.materials.append(mat_rock)
    water.data.materials.append(mat_water)

    for p in arch_parts:
        p.data.materials.append(mat_portal_ring if p == portal_ring else mat_stone_gate)
    for c in crystal_cyan_objs:
        c.data.materials.append(mat_crys_cyan)
    for c in crystal_magenta_objs:
        c.data.materials.append(mat_crys_magenta)
    for t in tree_trunks:
        t.data.materials.append(mat_trunk)
    for lf in tree_leaves:
        lf.data.materials.append(mat_leaf_glow)
    for s in stars:
        s.data.materials.append(mat_star)
    for orb, *_ in fireflies:
        orb.data.materials.append(mat_firefly)

    setup_world_twilight(scene)
    crys_light, portal_light = setup_lights(col_lights)
    setup_compositor_glow(scene)

    save_still_render(scene, os.path.join(SCREENSHOT_DIR, "03_lighting_and_materials.png"), samples=32)

    # --------------------------------------------------------------------------
    # 【工程4】20秒アニメーション設定＆代表フレーム（0秒 / 10秒 / 20秒）の撮影
    # --------------------------------------------------------------------------
    print("--- [工程4] 20秒アニメーション設定 ---")
    bpy.data.objects.remove(preview_cam, do_unlink=True)
    setup_camera_and_animation(scene, main_island, sat_islands, portal_ring, fireflies,
                               crys_light, portal_light, col_lights)

    for frame, filename in [
        (1, "04_keyframe_start_00s.png"),
        (TOTAL_FRAMES // 2, "05_keyframe_mid_10s.png"),
        (TOTAL_FRAMES, "06_keyframe_end_20s.png"),
    ]:
        scene.frame_set(frame)
        save_still_render(scene, os.path.join(SCREENSHOT_DIR, filename), samples=32)

    # 開始フレームに戻して .blend ファイルを保存
    scene.frame_set(1)
    blend_path = os.path.join(OUTPUT_DIR, "fantasy_landscape.blend")
    bpy.ops.wm.save_as_mainfile(filepath=blend_path)
    print(f"[SAVED] {blend_path}")
    print("=== シーン構築・工程スクショ保存完了 ===")


if __name__ == "__main__":
    main()

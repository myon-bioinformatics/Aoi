"""Optional publication rendering for the gait comparison guide."""
from functools import cache
from io import BytesIO


def gait_comparison_gif(data, font_path, *, image_modules, duration_ms=90):
    """Render three synchronized pose tracks supplied by the caller, without solving geometry."""
    if len(data) != 3 or not all(data.values()):
        raise ValueError("expected three nonempty tracks")
    if type(duration_ms) is not int or not 10 <= duration_ms <= 655350 or duration_ms % 10:
        raise ValueError("duration_ms must be whole centiseconds in GIF range")
    for poses in zip(*data.values(), strict=True):
        if len({pose["phase"] for pose in poses}) != 1:
            raise ValueError("tracks must share a phase grid")

    Image, ImageDraw, ImageFont = image_modules

    @cache
    def font(size):
        return ImageFont.truetype(font_path, size)

    navy, teal, red = "#172c43", "#00877f", "#d44319"
    frames = []
    for poses in zip(*data.values(), strict=True):
        image = Image.new("RGB", (990, 570), "#f4f7fa")
        draw = ImageDraw.Draw(image)

        def label(x, y, text, size=18, color=navy):
            draw.text((x, y), text, font=font(size), fill=color, anchor="mm")

        label(195, 36, "歩行姿勢と重心の位置", 30)
        label(845, 36, f"位相   {poses[0]['phase']:.3f}", 22)
        for k, (name, pose) in enumerate(zip(data, poses, strict=True)):
            ox = 102 + 326 * k

            def point(p):
                return round(ox + p[0] * 106), round(403 - p[1] * 106)

            nodes = pose["nodes"]
            cx, cy = point(pose["center_of_mass"])
            x, y = pose["center_from_stance"]
            draw.rounded_rectangle((ox-90, 75, ox+222, 504), 14, "white")
            label(ox+66, 101, name, 22)
            draw.line((ox-72, 403, ox+199, 403), "#bdcbd4", 2)
            for side, color in [("swing", "#91aabd"), ("stance", navy)]:
                points = [point(nodes[z]) for z in [side+"_foot", side+"_knee", "hip"]]
                draw.line(points, color, 7)
                for u, v in points:
                    draw.ellipse((u-5, v-5, u+5, v+5), color)
            draw.line([point(nodes["hip"]), point(nodes["trunk_tip"])], navy, 9)
            for v in range(cy, 404, 9):
                draw.line((cx, v, cx, v+4), red, 2)
            draw.line((ox, 403, cx, 403), red, 4)
            draw.ellipse((ox-6, 397, ox+6, 409), teal)
            draw.ellipse((cx-10, cy-10, cx+10, cy+10), red, "white", 3)
            label(ox+66, 443, f"水平差   {x:+.3f}", 21, red)
            label(ox+66, 477, f"高さ     {y:.3f}", 20)
        label(110, 535, "●  支持足", 19, teal)
        label(275, 535, "●  重心", 19, red)
        label(653, 535, "5本の棒は同じ線密度 ／ 距離はモデル単位", 18)
        frames.append(image.quantize(128))
    output = BytesIO()
    frames[0].save(output, format="GIF", save_all=True, append_images=frames[1:],
                   duration=duration_ms, loop=0)
    return output.getvalue()

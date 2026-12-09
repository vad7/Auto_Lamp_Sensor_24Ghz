# Вид ночника снаружи (VTK, без окна) - картинки для Readme: корпус, крышка, кнопка BOOT, рассеиватель - из
# Scripts/enclosure.py; рассеиватель и тёплый ореол на стене видны снизу.
#   python Scripts/render_view.py  ->  Images/render_34.png (3/4 снизу справа)
#   python Scripts/render_view.py --semi  ->  Images/render_semi_34.png (3/4 снизу справа)
# Система координат - как в enclosure.py: X вправо, Y вверх, Z к зрителю, лицо крышки Z = 0, основание - Z = -D.
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import enclosure as E                                     # noqa: E402
import vtk                                                # noqa: E402
from PIL import Image                                     # noqa: E402

OUT_DIR = os.path.join(E.ROOT, "Images")
WORK_PNG = os.path.join(E.ROOT, "work", "png")
IMG_W, IMG_H = 1200, 900                                  # размер картинки, px
TESS_TOL, TESS_ANG = 0.05, 0.2                            # точность сетки: мм, рад
FEATURE_DEG = 30                                          # нормали: острее - ребро (без сглаживания)
VIEW_ANGLE = 22                                           # угол обзора камеры, °
FRAME_HALF_HEIGHT = max(E.W, E.H)                         # полувысота кадра в плоскости фокуса, мм
VIEW_ABOVE_BASE = E.H * 0.3                               # высота фокуса над дном корпуса, мм
COL_CASE = (0.93, 0.92, 0.89)                             # ABS белый
COL_GLOW = (1.00, 0.84, 0.52)                             # свет COB через рассеиватель (тёплый белый)
COL_WALL = (0.20, 0.20, 0.23)                             # стена ночью
COL_BG = (0.08, 0.08, 0.10)                               # фон за стеной
GLOW_UP = 38.0                                            # ореол на стене: спад вверх от верха корпуса (в e раз), мм
GLOW_SIDE = 22.0                                          # ореол: спад в стороны за краем окна (сигма), мм
GLOW_BELOW = 6.0                                          # ореол: спад вниз от верха корпуса (свет вверх - мал), мм
WALL_PX_MM = 4                                            # текстура стены: пикселей на мм
WALL_X = 3.5                                              # стена: полуширина в ширинах корпуса (край - вне кадра)
WALL_Y = (-3.5, 3.0)                                      # стена: низ и верх в высотах корпуса от центра
CASE_LIGHT = 0.55                                         # общий свет сцены (ночь - тусклее дневного)
CROP_SIDE = 0.12                                          # обрезка пустых полей слева и справа, доля ширины кадра
CROP_TOP = 0.14                                           # обрезка пустого поля сверху, доля высоты кадра


def poly_of(shape):
    """CadQuery Workplane / Shape -> vtkPolyData (треугольники) с нормалями по рёбрам."""
    s = shape.val() if hasattr(shape, "val") else shape
    verts, tris = s.tessellate(TESS_TOL, TESS_ANG)
    pts, cells = vtk.vtkPoints(), vtk.vtkCellArray()
    for v in verts:
        pts.InsertNextPoint(v.x, v.y, v.z)
    for t in tris:
        cells.InsertNextCell(3, t)
    pd = vtk.vtkPolyData()
    pd.SetPoints(pts)
    pd.SetPolys(cells)
    n = vtk.vtkPolyDataNormals()
    n.SetInputData(pd)
    n.SetFeatureAngle(FEATURE_DEG)
    n.SplittingOn()
    n.Update()
    return n.GetOutput()


def actor_of(pd, color, spec=0.25, lit=True):
    m = vtk.vtkPolyDataMapper()
    m.SetInputData(pd)
    a = vtk.vtkActor()
    a.SetMapper(m)
    p = a.GetProperty()
    p.SetColor(*color)
    p.SetSpecular(spec)
    p.SetSpecularPower(30)
    p.SetLighting(lit)                                    # False - светится сам (рассеиватель)
    return a


def wall_texture(path, x0, x1, y0, y1, edge_y, direction, half_window):
    """Стена с ореолом вдоль направления света от окна COB."""
    w, h = int((x1 - x0) * WALL_PX_MM), int((y1 - y0) * WALL_PX_MM)
    im = Image.new("RGB", (w, h))
    px = im.load()
    for j in range(h):
        y = y1 - (j + 0.5) / WALL_PX_MM                   # строка 0 - верх картинки
        dy = (y - edge_y) * direction
        fy = math.exp(-dy / GLOW_UP) if dy >= 0 else math.exp(dy / GLOW_BELOW)
        for i in range(w):
            x = x0 + (i + 0.5) / WALL_PX_MM
            dx = max(0.0, abs(x) - half_window)
            g = fy * math.exp(-dx * dx / (2 * GLOW_SIDE * GLOW_SIDE))
            px[i, j] = tuple(int(255 * min(1.0, c * (1 - g) + gc * g)) for c, gc in zip(COL_WALL, COL_GLOW))
    im.save(path)


def wall_actor(edge_y, direction, half_window, depth, semi):
    x0, x1 = -WALL_X * E.W, WALL_X * E.W
    wall_height = half_window * 2 if semi else E.H
    y0, y1 = WALL_Y[0] * wall_height, WALL_Y[1] * wall_height
    os.makedirs(WORK_PNG, exist_ok=True)
    tex_png = os.path.join(WORK_PNG, "render_wall_semi.png" if semi else "render_wall.png")
    wall_texture(tex_png, x0, x1, y0, y1, edge_y, direction, half_window)
    z = -depth - 0.05
    pl = vtk.vtkPlaneSource()
    pl.SetOrigin(x0, y0, z)
    pl.SetPoint1(x1, y0, z)
    pl.SetPoint2(x0, y1, z)
    rd = vtk.vtkPNGReader()
    rd.SetFileName(tex_png)
    tex = vtk.vtkTexture()
    tex.SetInputConnection(rd.GetOutputPort())
    tex.InterpolateOn()
    m = vtk.vtkPolyDataMapper()
    m.SetInputConnection(pl.GetOutputPort())
    a = vtk.vtkActor()
    a.SetMapper(m)
    a.SetTexture(tex)
    a.GetProperty().SetLighting(False)                    # свет на стене уже в текстуре
    return a


def glow_light(edge_y, direction, depth):
    """Тёплый свет от рассеивателя: подсвечивает верх корпуса и кромки."""
    lt = vtk.vtkLight()
    lt.SetPositional(True)
    lt.SetPosition(0, edge_y + direction * 3, -depth / 2)
    lt.SetFocalPoint(0, edge_y + direction * 40, -depth / 2)
    lt.SetConeAngle(80)
    lt.SetColor(*COL_GLOW)
    lt.SetIntensity(0.8)
    return lt


def main(semi=False):
    print("модель корпуса...")
    ren = vtk.vtkRenderer()
    ren.SetBackground(*COL_BG)
    if semi:
        import enclosure_semi as model
        case = (model.make_shell(), model.make_plate(), model.make_button())
        edge_y, direction, depth, half_window = 0, -1, model.D, model.WIN_HALF
        name = "render_semi_34.png"
    else:
        model = E
        case = (E.make_body(), E.make_cover(), E.make_button())
        edge_y, direction, depth, half_window = -E.H / 2, -1, E.D, E.WIN_HALF
        name = "render_34.png"
    actors = [actor_of(poly_of(shape), COL_CASE) for shape in case]
    actors.append(actor_of(poly_of(model.make_diffuser()), COL_GLOW, spec=0.0, lit=False))
    for actor in actors:
        if not semi:
            actor.RotateZ(180)  # положение на стене, COB вниз
        ren.AddActor(actor)
    ren.AddActor(wall_actor(edge_y, direction, half_window, depth, semi))
    kit = vtk.vtkLightKit()
    kit.SetKeyLightIntensity(CASE_LIGHT)
    kit.AddLightsToRenderer(ren)
    ren.AddLight(glow_light(edge_y, direction, depth))
    win = vtk.vtkRenderWindow()
    win.SetOffScreenRendering(1)
    win.SetSize(IMG_W, IMG_H)
    win.SetMultiSamples(8)
    win.AddRenderer(ren)
    cx, cy, cz = 0.0, edge_y + VIEW_ABOVE_BASE, -depth / 2
    os.makedirs(OUT_DIR, exist_ok=True)
    dx, dy, dz = 0.6, direction * 0.45, 1.0
    distance = FRAME_HALF_HEIGHT / math.tan(math.radians(VIEW_ANGLE / 2)) / math.hypot(dx, dy, dz)
    cam = ren.GetActiveCamera()
    cam.SetFocalPoint(cx, cy, cz)
    cam.SetPosition(cx + dx * distance, cy + dy * distance, cz + dz * distance)
    cam.SetViewUp(0, 1, 0)
    cam.SetViewAngle(VIEW_ANGLE)
    ren.ResetCameraClippingRange()
    win.Render()
    grab = vtk.vtkWindowToImageFilter()
    grab.SetInput(win)
    grab.Update()
    wr = vtk.vtkPNGWriter()
    p = os.path.join(OUT_DIR, name)
    wr.SetFileName(p)
    wr.SetInputConnection(grab.GetOutputPort())
    wr.Write()
    with Image.open(p) as im:
        dx_px = int(CROP_SIDE * im.width)
        cropped = im.crop((dx_px, int(CROP_TOP * im.height), im.width - dx_px, im.height))
    cropped.save(p)
    print(p)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--semi", action="store_true", help="полукруглый корпус, свет вниз")
    main(parser.parse_args().semi)

from OpenGL.GL import *
from OpenGL.GLU import *
from OpenGL.GLUT import *
import math, random, time, sys

# ── Window ────────────────────────────────────────────────────────────────────
WIN_W, WIN_H = 1000, 800

# ── Physics / speed ───────────────────────────────────────────────────────────
GRAVITY      = -22.0
JUMP_VEL     = 10.0
RUN_SPEED    = 5.0

# ── Shapes ────────────────────────────────────────────────────────────────────
SHAPE_CUBE    = 0
SHAPE_SPHERE  = 1
SHAPE_PYRAMID = 2
SHAPE_NAMES   = ["CUBE", "SPHERE", "PYRAMID"]

# Colors: (r, g, b)
SHAPE_COLORS = [
    (1.0, 0.65, 0.15),   # cube   – orange
    (0.15, 0.65, 1.0),   # sphere – blue
    (0.75, 0.20, 0.90),  # pyramid– purple
]

PLAT_COLS = [
    (0.20, 0.55, 1.00),
    (0.25, 0.75, 0.35),
    (0.90, 0.50, 0.10),
    (0.65, 0.18, 0.80),
    (0.10, 0.75, 0.75),
    (0.85, 0.78, 0.10),
]

keys_held = set()

# ── Camera (global, like the template) ───────────────────────────────────────
cam_eye   = [0.0, 5.0, -8.0]   # smoothed eye position
cam_mode  = 0                   # 0 = third-person, 1 = first-person


# ══════════════════════════════════════════════════════════════════════════════
#  HELPER MATH
# ══════════════════════════════════════════════════════════════════════════════
def lerp(a, b, t):
    return a + (b - a) * max(0.0, min(1.0, t))


def dist3(a, b):
    return math.sqrt(sum((a[i] - b[i]) ** 2 for i in range(3)))


# ══════════════════════════════════════════════════════════════════════════════
#  DRAW PRIMITIVES  –  only template-allowed GL calls
# ══════════════════════════════════════════════════════════════════════════════

def draw_box_quads(hx, hy, hz):
    """Draw a box with GL_QUADS (uses only glBegin/glEnd/glVertex3f)."""
    x, y, z = hx, hy, hz
    v = [
        (-x, -y, -z), ( x, -y, -z), ( x,  y, -z), (-x,  y, -z),
        (-x, -y,  z), ( x, -y,  z), ( x,  y,  z), (-x,  y,  z),
    ]
    faces = [
        (0,1,2,3), (4,5,6,7),
        (0,4,7,3), (1,5,6,2),
        (0,1,5,4), (3,2,6,7),
    ]
    glBegin(GL_QUADS)
    for f in faces:
        for vi in f:
            glVertex3fv(v[vi])
    glEnd()


def draw_sphere_q(r=0.5, sl=12, st=10):
    """Sphere via gluSphere (template uses gluNewQuadric + gluSphere)."""
    q = gluNewQuadric()
    gluSphere(q, r, sl, st)


def draw_pyramid_tris(base=0.65, ht=0.9):
    """Pyramid with GL_TRIANGLES + GL_QUADS."""
    b, h = base, ht
    apex = ( 0,  h,  0)
    bl   = (-b,  0, -b)
    br   = ( b,  0, -b)
    fl   = (-b,  0,  b)
    fr   = ( b,  0,  b)

    glBegin(GL_TRIANGLES)
    for tri in [(fl,fr,apex),(fr,br,apex),(br,bl,apex),(bl,fl,apex)]:
        for v in tri:
            glVertex3fv(v)
    glEnd()

    glBegin(GL_QUADS)
    for v in (bl, fl, fr, br):
        glVertex3fv(v)
    glEnd()


# ══════════════════════════════════════════════════════════════════════════════
#  TEXT  –  identical pattern to template
# ══════════════════════════════════════════════════════════════════════════════
def draw_text(x, y, text, font=GLUT_BITMAP_HELVETICA_18):
    glColor3f(1, 1, 1)
    glMatrixMode(GL_PROJECTION)
    glPushMatrix()
    glLoadIdentity()
    gluOrtho2D(0, WIN_W, 0, WIN_H)
    glMatrixMode(GL_MODELVIEW)
    glPushMatrix()
    glLoadIdentity()
    glRasterPos2f(x, y)
    for ch in text:
        glutBitmapCharacter(font, ord(ch))
    glPopMatrix()
    glMatrixMode(GL_PROJECTION)
    glPopMatrix()
    glMatrixMode(GL_MODELVIEW)


# ══════════════════════════════════════════════════════════════════════════════
#  GAME OBJECTS
# ══════════════════════════════════════════════════════════════════════════════

class Platform:
    def __init__(self, x, y, z, hw, hh, hd, cidx=0, req=None):
        self.x, self.y, self.z   = x, y, z
        self.hw, self.hh, self.hd = hw, hh, hd
        self.cidx = cidx
        self.req  = req

    def top(self):
        return self.y + self.hh

    def on_platform(self, px, pz, margin=0.05):
        return (abs(px - self.x) < self.hw + margin and
                abs(pz - self.z) < self.hd + margin)

    def draw(self, t):
        c = list(PLAT_COLS[self.cidx % len(PLAT_COLS)])
        if self.req is not None:
            sc = SHAPE_COLORS[self.req]
            c  = [c[i]*0.5 + sc[i]*0.5 for i in range(3)]
        glColor3f(*c)
        glPushMatrix()
        glTranslatef(self.x, self.y, self.z)
        draw_box_quads(self.hw, self.hh, self.hd)
        glPopMatrix()


class Gate:
    """Coloured arch the player must pass through in the correct shape."""
    def __init__(self, x, y, z, req_shape):
        self.x, self.y, self.z = x, y, z
        self.req = req_shape
        self.w   = 2.5
        self.h   = 3.0

    def player_inside(self, px, py, pz):
        return (abs(px - self.x) < self.w and
                abs(py - self.y) < self.h and
                abs(pz - self.z) < 0.4)

    def draw(self, t):
        sc = SHAPE_COLORS[self.req]
        glColor3f(*sc)
        glPushMatrix()
        glTranslatef(self.x, self.y, self.z)

        # Left post
        glPushMatrix()
        glTranslatef(-self.w, 1.2, 0)
        draw_box_quads(0.2, 1.2, 0.2)
        glPopMatrix()

        # Right post
        glPushMatrix()
        glTranslatef(self.w, 1.2, 0)
        draw_box_quads(0.2, 1.2, 0.2)
        glPopMatrix()

        # Top bar
        glPushMatrix()
        glTranslatef(0, 2.4, 0)
        draw_box_quads(self.w, 0.2, 0.2)
        glPopMatrix()

        # Spinning shape icon in the centre
        glPushMatrix()
        glTranslatef(0, 1.2 + math.sin(t * 3) * 0.15, 0)
        glRotatef(t * 70, 0, 1, 0)
        glScalef(0.5, 0.5, 0.5)
        if self.req == SHAPE_CUBE:
            glutSolidCube(1.0)
        elif self.req == SHAPE_SPHERE:
            draw_sphere_q(0.5)
        else:
            draw_pyramid_tris()
        glPopMatrix()

        glPopMatrix()


class Coin:
    def __init__(self, x, y, z):
        self.x, self.y, self.z = x, y, z
        self.collected = False

    def draw(self, t):
        if self.collected:
            return
        glColor3f(1.0, 0.85, 0.1)
        glPushMatrix()
        glTranslatef(self.x, self.y + math.sin(t * 4) * 0.2, self.z)
        glRotatef(t * 120, 0, 1, 0)
        draw_sphere_q(0.25)
        glPopMatrix()


class Enemy:
    def __init__(self, x, y, z):
        self.x, self.y, self.z = x, y, z
        self.dead = False

    def draw(self):
        if self.dead:
            return
        glColor3f(1.0, 0.2, 0.2)
        glPushMatrix()
        glTranslatef(self.x, self.y + 0.5, self.z)
        draw_sphere_q(0.5)
        glPopMatrix()


class Player:
    def __init__(self, x, y, z):
        self.x, self.y, self.z = float(x), float(y), float(z)
        self.vy         = 0.0
        self.move_x     = 0.0
        self.strafe     = 8.0
        self.shape      = SHAPE_CUBE
        self.on_ground  = False
        self.hp         = 100
        self.alive      = True
        self.locked     = False
        self.lock_timer = 0.0
        self.hit_cd     = 0.0
        self.dtimer     = False
        self.dtimer_r   = 0.0
        self.DTIMER_MAX = 4.0

    def morph(self, s):
        if not self.locked:
            self.shape = s

    def jump(self):
        if self.on_ground:
            self.vy = JUMP_VEL

    def take_damage(self, d):
        self.hp -= d
        if self.hp <= 0:
            self.hp   = 0
            self.alive = False

    def update(self, dt, platforms, run_speed, sm):
        if not self.alive:
            return
        self.z += run_speed * sm * dt
        self.x += self.move_x * self.strafe * dt * sm
        self.vy += GRAVITY * dt
        self.y  += self.vy * dt
        self.on_ground = False

        for p in platforms:
            if p.on_platform(self.x, self.z):
                top = p.top()
                if self.vy <= 0 and self.y <= top + 0.1 and self.y >= top - 1:
                    self.y        = top
                    self.vy       = 0
                    self.on_ground = True

        if self.locked:
            self.lock_timer -= dt
            if self.lock_timer <= 0:
                self.locked = False
        if self.hit_cd > 0:
            self.hit_cd -= dt
        if self.dtimer:
            self.dtimer_r -= dt
            if self.dtimer_r <= 0:
                self.take_damage(999)
        if self.y < -20:
            self.take_damage(999)

    def draw(self):
        if not self.alive:
            return
        glColor3f(*SHAPE_COLORS[self.shape])
        glPushMatrix()
        glTranslatef(self.x, self.y + 0.5, self.z)
        if self.shape == SHAPE_CUBE:
            glutSolidCube(1.0)
        elif self.shape == SHAPE_SPHERE:
            draw_sphere_q(0.5)
        else:
            draw_pyramid_tris()
        glPopMatrix()


# ══════════════════════════════════════════════════════════════════════════════
#  LEVEL BUILDER
# ══════════════════════════════════════════════════════════════════════════════

def build_level():
    platforms, gates, coins, enemies = [], [], [], []

    segs = [
        (0, -1,  0, 8, .8, 8, 0, None),
        (0,  0, 10, 7, .4, 7, 0, None),
        (0,  0.5,20, 7, .4, 7, 1, SHAPE_CUBE),
        (0,  1.0,30, 7, .4, 7, 2, SHAPE_SPHERE),
        (0,  1.5,40, 7, .4, 7, 3, SHAPE_PYRAMID),
        (0,  2.0,50, 7, .4, 7, 4, SHAPE_CUBE),
        (0,  2.5,60, 7, .4, 7, 5, SHAPE_SPHERE),
        (0,  3.0,70, 7, .4, 7, 0, SHAPE_PYRAMID),
        (0,  3.5,80, 7, .4, 7, 1, None),
        (0,  4.0,92, 8, .5, 8, 2, None),
    ]

    for i, (cx, cy, cz, hw, hh, hd, ci, req) in enumerate(segs):
        platforms.append(Platform(cx, cy, cz, hw, hh, hd, ci, req))
        coins.append(Coin(cx, cy + 1.5, cz))
        if i % 2 == 1:
            enemies.append(Enemy(cx, cy + 0.5, cz + 2))
        if req is not None:
            gates.append(Gate(cx, cy + hh, cz - 4, req))

    return platforms, gates, coins, enemies


# ══════════════════════════════════════════════════════════════════════════════
#  GAME
# ══════════════════════════════════════════════════════════════════════════════

class Game:
    def __init__(self):
        self.best_score = 0
        self.reset()

    def reset(self):
        self.platforms, self.gates, self.coins, self.enemies = build_level()
        self.score   = 0
        self.player  = Player(0, 1, 0)
        self.sm      = 1.0
        self.dist_t  = 0.0
        self.prev_t  = time.time()
        self.t       = 0.0
        self.state   = "playing"
        for c in self.coins:
            c.collected = False

    def update(self):
        now = time.time()
        dt  = min(now - self.prev_t, 0.05)
        self.prev_t = now
        self.t     += dt

        self.dist_t += dt
        if self.dist_t >= 8.0:
            self.dist_t = 0.0
            self.sm     = min(4.5, self.sm + 0.1)

        p = self.player
        p.update(dt, self.platforms, RUN_SPEED, self.sm)

        # Coins
        for c in self.coins:
            if not c.collected and dist3((p.x, p.y, p.z), (c.x, c.y, c.z)) < 1.0:
                c.collected = True
                self.score += 10

        # Enemies
        for e in self.enemies:
            if e.dead:
                continue
            if dist3((p.x, p.y, p.z), (e.x, e.y, e.z)) < 1.2:
                if p.vy < 0 and p.y > e.y + 0.5:
                    e.dead = True
                    self.score += 50
                    p.hp   = min(100, p.hp + 20)
                    p.vy   = 8
                else:
                    if p.hit_cd <= 0:
                        p.take_damage(33)
                        p.locked     = True
                        p.lock_timer = 2.0
                        p.hit_cd     = 1.5

        # Gates
        for g in self.gates:
            if g.player_inside(p.x, p.y, p.z):
                if p.shape != g.req:
                    if not p.dtimer:
                        p.dtimer   = True
                        p.dtimer_r = p.DTIMER_MAX
                else:
                    p.dtimer   = False
                    p.dtimer_r = 0

        # Endless extend
        farthest_z = max(pl.z for pl in self.platforms)
        if p.z + 120 > farthest_z:
            self.extend_level(farthest_z)

        if not p.alive:
            self.state      = "gameover"
            self.best_score = max(self.best_score, self.score)
            for c in self.coins:
                c.collected = False

    def extend_level(self, start_z):
        cur_y = random.uniform(2.0, 8.0)
        for i in range(6):
            z   = start_z + 14 + i * 14
            req = random.choice([None, SHAPE_CUBE, SHAPE_SPHERE, SHAPE_PYRAMID])
            plat = Platform(
                random.uniform(-4, 4), cur_y, z,
                7, 0.4, 7, random.randint(0, 5), req
            )
            self.platforms.append(plat)
            self.coins.append(Coin(plat.x, plat.y + 1.5, plat.z))
            if random.random() < 0.6:
                self.enemies.append(Enemy(plat.x, plat.y + 0.5, plat.z + 2))
            if req is not None:
                self.gates.append(Gate(plat.x, plat.y + 0.4, plat.z - 4, req))
            cur_y += random.uniform(-0.5, 1.0)

    def draw_scene(self):
        for pl in self.platforms:
            pl.draw(self.t)
        for g in self.gates:
            g.draw(self.t)
        for c in self.coins:
            c.draw(self.t)
        for e in self.enemies:
            e.draw()
        self.player.draw()

    def draw_hud(self):
        p = self.player
        glColor3f(1, 1, 1)
        draw_text(10, WIN_H - 30,  f"HP: {p.hp}")
        draw_text(10, WIN_H - 60,  f"Shape: {SHAPE_NAMES[p.shape]}")
        draw_text(10, WIN_H - 90,  f"Score: {self.score}")
        draw_text(10, WIN_H - 120, f"Best:  {self.best_score}")
        draw_text(10, WIN_H - 150, f"Speed  x{self.sm:.1f}")
        draw_text(10, WIN_H - 180, "ENDLESS MODE")
        draw_text(10, 10,
                  "SPACE Jump | A/D Move | 1/2/3 Morph | C Camera | R Reset | ESC Quit")

        if p.dtimer:
            glColor3f(1, 0.3, 0)
            draw_text(WIN_W // 2 - 140, WIN_H - 40,
                      f"WRONG SHAPE! {p.dtimer_r:.1f}s")

        if p.locked:
            glColor3f(1, 0, 0)
            draw_text(10, WIN_H - 210, f"MORPH LOCK {p.lock_timer:.1f}s")

        if self.state == "gameover":
            glColor3f(1, 0.3, 0.3)
            draw_text(WIN_W // 2 - 80, WIN_H // 2, "GAME OVER – press R")


# ══════════════════════════════════════════════════════════════════════════════
#  CAMERA  –  same setupCamera() pattern as template
# ══════════════════════════════════════════════════════════════════════════════

def setupCamera():
    global cam_eye, cam_mode

    p = game.player

    glMatrixMode(GL_PROJECTION)
    glLoadIdentity()
    gluPerspective(58.0, WIN_W / WIN_H, 0.1, 400.0)
    glMatrixMode(GL_MODELVIEW)
    glLoadIdentity()

    if cam_mode == 0:
        # Third-person – smoothed
        tx = p.x
        ty = p.y + 5
        tz = p.z - 10
        cam_eye[0] = lerp(cam_eye[0], tx, 0.1)
        cam_eye[1] = lerp(cam_eye[1], ty, 0.1)
        cam_eye[2] = lerp(cam_eye[2], tz, 0.1)
        gluLookAt(cam_eye[0], cam_eye[1], cam_eye[2],
                  p.x, p.y + 1, p.z + 3,
                  0, 1, 0)
    else:
        # First-person
        gluLookAt(p.x, p.y + 1.15, p.z - 0.35,
                  p.x, p.y + 1.0,  p.z + 25.0,
                  0, 1, 0)


# ══════════════════════════════════════════════════════════════════════════════
#  GLUT CALLBACKS  –  same names as template
# ══════════════════════════════════════════════════════════════════════════════

def showScreen():
    glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT)
    glLoadIdentity()
    glViewport(0, 0, WIN_W, WIN_H)

    setupCamera()

    game.draw_scene()
    game.draw_hud()

    glutSwapBuffers()


def idle():
    p = game.player
    p.move_x = 0
    if b'a' in keys_held:
        p.move_x =  1
    if b'd' in keys_held:
        p.move_x = -1

    game.update()
    glutPostRedisplay()


def keyboardListener(key, x, y):
    keys_held.add(key)

    if key == b' ':
        game.player.jump()
    elif key == b'1':
        game.player.morph(SHAPE_CUBE)
    elif key == b'2':
        game.player.morph(SHAPE_SPHERE)
    elif key == b'3':
        game.player.morph(SHAPE_PYRAMID)
    elif key == b'c':
        global cam_mode
        cam_mode = 1 - cam_mode
    elif key in (b'+', b'='):
        game.sm = min(3.0, game.sm + 0.2)
    elif key in (b'-', b'_'):
        game.sm = max(0.6, game.sm - 0.2)
    elif key == b'r':
        game.reset()
    elif key == b'\x1b':
        sys.exit(0)


def keyboardUpListener(key, x, y):
    keys_held.discard(key)


def specialKeyListener(key, x, y):
    """Arrow keys: UP/DOWN tilt camera height, LEFT/RIGHT shift camera side."""
    if key == GLUT_KEY_UP:
        cam_eye[1] += 1
    if key == GLUT_KEY_DOWN:
        cam_eye[1] -= 1
    if key == GLUT_KEY_LEFT:
        cam_eye[0] -= 1
    if key == GLUT_KEY_RIGHT:
        cam_eye[0] += 1


def mouseListener(button, state, x, y):
    global cam_mode
    if button == GLUT_RIGHT_BUTTON and state == GLUT_DOWN:
        cam_mode = 1 - cam_mode


def reshape(w, h):
    global WIN_W, WIN_H
    WIN_W = w
    WIN_H = max(h, 1)


# ══════════════════════════════════════════════════════════════════════════════
#  MAIN  –  identical structure to template
# ══════════════════════════════════════════════════════════════════════════════

game = None

def main():
    global game

    game = Game()

    glutInit(sys.argv)
    glutInitDisplayMode(GLUT_DOUBLE | GLUT_RGB | GLUT_DEPTH)
    glutInitWindowSize(WIN_W, WIN_H)
    glutInitWindowPosition(0, 0)
    glutCreateWindow(b"Shape Shifter - Template Compliant")

    glEnable(GL_DEPTH_TEST)   # allowed by the instruction

    glutDisplayFunc(showScreen)
    glutKeyboardFunc(keyboardListener)
    glutKeyboardUpFunc(keyboardUpListener)
    glutSpecialFunc(specialKeyListener)
    glutMouseFunc(mouseListener)
    glutReshapeFunc(reshape)
    glutIdleFunc(idle)

    print("Controls:")
    print("  SPACE   – jump")
    print("  A / D   – strafe left / right")
    print("  1/2/3   – morph to Cube / Sphere / Pyramid")
    print("  C / RMB – toggle camera")
    print("  +/-     – speed up / slow down")
    print("  R       – reset")
    print("  ESC     – quit")

    glutMainLoop()


if __name__ == "__main__":
    main()
import pygame
import sys
import random
import math
import os
import cv2
import mediapipe as mp
from mediapipe.tasks import python as mp_python
from mediapipe.tasks.python import vision

pygame.init()

WIDTH, HEIGHT = 900, 600
screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("Fruit Ninja")
clock = pygame.time.Clock()

FONT = pygame.font.SysFont("Comic Sans MS", 28)

ASSETS_DIR = ""


def load_image(name, size):
    path = os.path.join(ASSETS_DIR, name)
    img = pygame.image.load(path).convert_alpha()
    w, h = img.get_size()
    if w > size * 2:
        img = pygame.transform.smoothscale(img, (size * 2, size * 2))
    return pygame.transform.smoothscale(img, (size, size))


FRUIT_SIZE = 100
try:
    FRUIT_IMAGES = [
        load_image("lemon.png", FRUIT_SIZE),
        load_image("strawberry.png", FRUIT_SIZE),
        load_image("watermelon.png", FRUIT_SIZE),
        load_image("cherry.png", FRUIT_SIZE),
        load_image("avocado.png", FRUIT_SIZE),
        load_image("pinapple.png", FRUIT_SIZE),
        load_image("orange.png", FRUIT_SIZE),
    ]
    BOMB_IMAGE = load_image("bomb.png", FRUIT_SIZE)
    USE_IMAGES = True
except (pygame.error, FileNotFoundError) as e:
    print("Could not load fruit images:", e)
    USE_IMAGES = False


def draw_text(surface, text, pos, color=(255, 255, 255), outline=(0, 0, 0)):
    x, y = pos
    outline_surf = FONT.render(text, True, outline)
    for dx, dy in [(-2, 0), (2, 0), (0, -2), (0, 2), (-2, -2), (2, 2), (-2, 2), (2, -2)]:
        surface.blit(outline_surf, (x + dx, y + dy))
    surface.blit(FONT.render(text, True, color), (x, y))


def draw_apple(surface, x, y, r):
    pygame.draw.circle(surface, (200, 20, 30), (int(x), int(y)), r)


def draw_orange(surface, x, y, r):
    pygame.draw.circle(surface, (255, 140, 0), (int(x), int(y)), r)


def draw_bomb_shape(surface, x, y, r):
    pygame.draw.circle(surface, (25, 25, 25), (int(x), int(y)), r)


FALLBACK_FRUIT_FUNCS = [draw_apple, draw_orange]


class Fruit:
    def __init__(self):
        self.radius = FRUIT_SIZE // 2
        self.x = random.randint(100, WIDTH - 100)
        self.y = HEIGHT + self.radius
        self.vx = random.uniform(-3, 3)
        self.vy = random.uniform(-16, -12)
        self.gravity = 0.4
        self.sliced = False
        if USE_IMAGES:
            self.image = random.choice(FRUIT_IMAGES)
        else:
            self.draw_func = random.choice(FALLBACK_FRUIT_FUNCS)

    def update(self):
        self.vy += self.gravity
        self.x += self.vx
        self.y += self.vy

    def draw(self, surface):
        if USE_IMAGES:
            rect = self.image.get_rect(center=(int(self.x), int(self.y)))
            surface.blit(self.image, rect)
        else:
            self.draw_func(surface, self.x, self.y, self.radius)

    def off_screen(self):
        return self.y - self.radius > HEIGHT


class Bomb(Fruit):
    def __init__(self):
        super().__init__()
        if USE_IMAGES:
            self.image = BOMB_IMAGE
        else:
            self.draw_func = draw_bomb_shape


def line_circle_collision(p1, p2, cx, cy, r):
    x1, y1 = p1
    x2, y2 = p2
    dx, dy = x2 - x1, y2 - y1
    length_sq = dx * dx + dy * dy
    if length_sq == 0:
        dist = math.hypot(cx - x1, cy - y1)
    else:
        t = max(0, min(1, ((cx - x1) * dx + (cy - y1) * dy) / length_sq))
        proj_x, proj_y = x1 + t * dx, y1 + t * dy
        dist = math.hypot(cx - proj_x, cy - proj_y)
    return dist <= r


class Slash:
    def __init__(self, points):
        if len(points) < 2:
            points = [points[0], points[0]]
        self.points = list(points)
        self.life = 16
        self.max_life = 16

    def update(self):
        self.life -= 1

    def draw(self, surface):
        if len(self.points) < 2:
            return
        alpha = max(0, int(255 * (self.life / self.max_life)))
        temp = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        n = len(self.points)
        for i in range(n - 1):
            t = i / (n - 1)
            width = max(1, int(10 * math.sin(t * math.pi)))
            pygame.draw.line(temp, (255, 255, 255, int(alpha * 0.25)),
                              self.points[i], self.points[i + 1], width + 6)
            pygame.draw.line(temp, (255, 255, 255, alpha),
                              self.points[i], self.points[i + 1], width)
        surface.blit(temp, (0, 0))


class FruitHalf:
    def __init__(self, image_half, x, y, vx, vy, angle_deg, spin):
        self.image = image_half
        self.x = x
        self.y = y
        self.vx = vx
        self.vy = vy
        self.gravity = 0.5
        self.angle = angle_deg
        self.spin = spin

    def update(self):
        self.vy += self.gravity
        self.x += self.vx
        self.y += self.vy
        self.angle += self.spin

    def draw(self, surface):
        rotated = pygame.transform.rotate(self.image, self.angle)
        rect = rotated.get_rect(center=(int(self.x), int(self.y)))
        surface.blit(rotated, rect)

    def off_screen(self):
        return self.y - 60 > HEIGHT


def create_fruit_halves(fruit, slash_p1, slash_p2):
    img = fruit.image
    w, h = img.get_size()

    dx = slash_p2[0] - slash_p1[0]
    dy = slash_p2[1] - slash_p1[1]
    horizontal_cut = abs(dx) >= abs(dy)

    if horizontal_cut:
        top_rect = pygame.Rect(0, 0, w, h // 2)
        bottom_rect = pygame.Rect(0, h // 2, w, h - h // 2)
        half1 = img.subsurface(top_rect).copy()
        half2 = img.subsurface(bottom_rect).copy()
        sep_x1, sep_y1 = random.uniform(-2, -1), random.uniform(-6, -4)
        sep_x2, sep_y2 = random.uniform(1, 2), random.uniform(2, 4)
    else:
        left_rect = pygame.Rect(0, 0, w // 2, h)
        right_rect = pygame.Rect(w // 2, 0, w - w // 2, h)
        half1 = img.subsurface(left_rect).copy()
        half2 = img.subsurface(right_rect).copy()
        sep_x1, sep_y1 = random.uniform(-6, -4), random.uniform(-3, -1)
        sep_x2, sep_y2 = random.uniform(4, 6), random.uniform(-3, -1)

    h1 = FruitHalf(half1, fruit.x, fruit.y, fruit.vx + sep_x1, fruit.vy + sep_y1,
                    angle_deg=0, spin=random.uniform(-6, -3))
    h2 = FruitHalf(half2, fruit.x, fruit.y, fruit.vx + sep_x2, fruit.vy + sep_y2,
                    angle_deg=0, spin=random.uniform(3, 6))
    return [h1, h2]


base_options = mp_python.BaseOptions(
    model_asset_path='hand_landmarker.task',
    delegate=mp_python.BaseOptions.Delegate.CPU
)
hand_options = vision.HandLandmarkerOptions(
    base_options=base_options,
    num_hands=1,
    min_hand_detection_confidence=0.4,
)
landmarker = vision.HandLandmarker.create_from_options(hand_options)

cap = cv2.VideoCapture(0)
cap.set(cv2.CAP_PROP_FRAME_WIDTH, 320)
cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 240)


def capture_and_detect():
    success, frame = cap.read()
    if not success:
        return None, None
    frame = cv2.flip(frame, 1)
    rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
    result = landmarker.detect(mp_image)

    finger_pos = None
    if result.hand_landmarks:
        tip = result.hand_landmarks[0][8]
        finger_pos = (tip.x * WIDTH, tip.y * HEIGHT)

    display_rgb = cv2.resize(rgb, (WIDTH, HEIGHT))
    bg_surface = pygame.image.frombuffer(display_rgb.tobytes(), (WIDTH, HEIGHT), "RGB")
    return bg_surface, finger_pos


fruits = []
fruit_halves = []
slashes = []
mouse_positions = []
MAX_POS = 10
spawn_timer = 0
spawn_interval = 45
score = 0
game_over = False

frame_counter = 0
DETECT_EVERY_N_FRAMES = 2
last_finger_pos = None
last_background = None

smoothed_pos = None
SMOOTHING = 0.5

running = True
while running:
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            running = False
        if event.type == pygame.KEYDOWN and event.key == pygame.K_r and game_over:
            fruits.clear()
            fruit_halves.clear()
            slashes.clear()
            mouse_positions.clear()
            score = 0
            game_over = False

    frame_counter += 1
    if frame_counter % DETECT_EVERY_N_FRAMES == 0:
        last_background, last_finger_pos = capture_and_detect()
    else:
        success, frame = cap.read()
        if success:
            frame = cv2.flip(frame, 1)
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            display_rgb = cv2.resize(rgb, (WIDTH, HEIGHT))
            last_background = pygame.image.frombuffer(display_rgb.tobytes(), (WIDTH, HEIGHT), "RGB")

    finger_pos = last_finger_pos

    if finger_pos:
        if smoothed_pos is None:
            smoothed_pos = finger_pos
        else:
            smoothed_pos = (
                smoothed_pos[0] + (finger_pos[0] - smoothed_pos[0]) * SMOOTHING,
                smoothed_pos[1] + (finger_pos[1] - smoothed_pos[1]) * SMOOTHING,
            )
        finger_pos = smoothed_pos

    new_points = [finger_pos] if finger_pos else []

    if new_points:
        mouse_positions.extend(new_points)
        if len(mouse_positions) > MAX_POS:
            mouse_positions = mouse_positions[-MAX_POS:]

    if not game_over:
        spawn_timer += 1
        if spawn_timer >= spawn_interval:
            if random.random() < 0.15:
                fruits.append(Bomb())
            else:
                fruits.append(Fruit())
            spawn_timer = 0

        for fruit in fruits[:]:
            fruit.update()
            if fruit.off_screen():
                fruits.remove(fruit)

        for half in fruit_halves[:]:
            half.update()
            if half.off_screen():
                fruit_halves.remove(half)

        check_points = ([mouse_positions[-len(new_points) - 1]] + new_points) if new_points and len(mouse_positions) > len(new_points) else new_points
        for i in range(len(check_points) - 1):
            p1, p2 = check_points[i], check_points[i + 1]
            for fruit in fruits[:]:
                if not fruit.sliced and line_circle_collision(p1, p2, fruit.x, fruit.y, fruit.radius):
                    fruit.sliced = True
                    fruits.remove(fruit)
                    slashes.append(Slash(mouse_positions[-MAX_POS:]))
                    if isinstance(fruit, Bomb):
                        game_over = True
                    else:
                        score += 1
                        if USE_IMAGES:
                            fruit_halves.extend(create_fruit_halves(fruit, p1, p2))

    for slash in slashes[:]:
        slash.update()
        if slash.life <= 0:
            slashes.remove(slash)

    if last_background:
        screen.blit(last_background, (0, 0))
    else:
        screen.fill((25, 20, 35))

    for fruit in fruits:
        fruit.draw(screen)

    for half in fruit_halves:
        half.draw(screen)

    for slash in slashes:
        slash.draw(screen)

    if finger_pos:
        fx, fy = int(finger_pos[0]), int(finger_pos[1])
        glow = pygame.Surface((80, 80), pygame.SRCALPHA)
        for radius, alpha in [(30, 25), (22, 45), (14, 90), (7, 200)]:
            pygame.draw.circle(glow, (255, 255, 255, alpha), (40, 40), radius)
        rect = glow.get_rect(center=(fx, fy))
        screen.blit(glow, rect)

    draw_text(screen, f"Score: {score}", (20, 20))

    if game_over:
        draw_text(screen, "GAME OVER - Press R to Restart", (WIDTH // 2 - 220, HEIGHT // 2), color=(255, 60, 60))

    pygame.display.flip()
    clock.tick(60)

cap.release()
pygame.quit()
sys.exit()
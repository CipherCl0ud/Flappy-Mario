import os
import random
import customtkinter as ctk
from PIL import Image, ImageTk

# ---------- CONFIG ----------

WIN_WIDTH = 854          # 16:9 aspect ratio
WIN_HEIGHT = 480         # 16:9 aspect ratio
GROUND_HEIGHT = 70

GRAVITY = 0.5
FLAP_STRENGTH = -8
PIPE_SPEED = 3
PIPE_INTERVAL = 1600     # ms between new pipes
PIPE_GAP = 160
PIPE_WIDTH = 70

UPDATE_MS = 16           # ~60 FPS


class FlappyMarioApp:
    def __init__(self):
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")

        self.root = ctk.CTk()
        self.root.title("Flappy Mario")
        self.root.geometry(f"{WIN_WIDTH}x{WIN_HEIGHT}")
        self.root.resizable(False, False)

        # game state
        self.running = False
        self.show_intro = True
        self.score = 0
        self.lives = 3

        # scores
        self.highscore = 0
        self.highscore_path = os.path.join(
            os.path.dirname(os.path.abspath(__file__)),
            "highscore.txt",
        )
        self.load_highscore()

        # player
        self.mario_x = WIN_WIDTH // 4
        self.mario_y = (WIN_HEIGHT - 60) // 2
        self.mario_vel = 0
        self.mario_radius = 14   # collision radius

        # pipes
        self.pipes = []

        # background
        self.bg_image = None
        self.bg_image_tk = None

        # ground texture
        self.ground_img = None
        self.ground_img_tk = None
        self.ground_tile_width = 0
        self.ground_tile_height = 0

        # mario animation (single image reused for all states)
        self.mario_idle_frames = []
        self.mario_run_frames = []
        self.mario_flap_frames = []
        self.mario_state = "idle"       # "idle", "run", "flap"
        self.mario_frame_index = 0
        self.mario_anim_counter = 0

        # parallax + clouds
        self.bg_offset = 0
        self.ground_offset = 0
        self.clouds = []

        self.build_layout()
        self.root.bind("<Key>", self.on_key_press)

    # ---------- HIGH SCORE PERSISTENCE ----------

    def load_highscore(self):
        if os.path.exists(self.highscore_path):
            try:
                with open(self.highscore_path, "r", encoding="utf-8") as f:
                    self.highscore = int(f.read().strip() or 0)
            except Exception:
                self.highscore = 0

    def save_highscore(self):
        try:
            with open(self.highscore_path, "w", encoding="utf-8") as f:
                f.write(str(self.highscore))
        except Exception:
            pass

    # ---------- UI ----------

    def build_layout(self):
        top = ctk.CTkFrame(self.root)
        top.pack(fill="x", padx=10, pady=10)

        self.status_label = ctk.CTkLabel(top, text="Ready", font=("Consolas", 14, "bold"))
        self.status_label.pack(side="left")

        self.canvas = ctk.CTkCanvas(
            self.root,
            width=WIN_WIDTH,
            height=WIN_HEIGHT - 60,
            bg="#000000",
            highlightthickness=0,
        )
        self.canvas.pack(padx=10, pady=(0, 10))

        bottom = ctk.CTkFrame(self.root)
        bottom.pack(fill="x", padx=10, pady=(0, 10))

        self.start_button = ctk.CTkButton(bottom, text="Start", command=self.start_game)
        self.start_button.pack(side="left")

        self.reset_button = ctk.CTkButton(bottom, text="Reset", command=self.reset_game)
        self.reset_button.pack(side="left", padx=(10, 0))

        # use your exact asset paths
        self.load_background_image()
        self.load_ground_texture()
        self.load_mario_sprites()
        self.reset_clouds()

        self.draw_static_world()
        self.draw_all()
        self.draw_scanlines()
        self.draw_intro_screen()
        self.intro_loop()

    def load_background_image(self):
        """Load space background and stretch to canvas."""
        path = r"D:\Project\FlappyMario\assets\background_img.png"
        img = Image.open(path)
        img = img.resize((WIN_WIDTH, WIN_HEIGHT - 60), Image.LANCZOS)
        self.bg_image = img
        self.bg_image_tk = ImageTk.PhotoImage(img)

    def load_ground_texture(self):
        """Load the sci-fi ground texture tile."""
        path = r"D:\Project\FlappyMario\assets\ground_img.png"
        img = Image.open(path)
        self.ground_img = img
        self.ground_img_tk = ImageTk.PhotoImage(img)
        self.ground_tile_width, self.ground_tile_height = img.size

    def load_mario_sprites(self):
        """Load Mario frames; currently all states use mario.png."""
        path = r"D:\Project\FlappyMario\assets\mario.png"
        img = Image.open(path)
        img = img.resize((40, 40), Image.LANCZOS)
        frame = ImageTk.PhotoImage(img)

        # one frame reused for all states; you can later extend to multiple frames
        self.mario_idle_frames = [frame]
        self.mario_run_frames = [frame]
        self.mario_flap_frames = [frame]

        self.mario_state = "idle"
        self.mario_frame_index = 0
        self.mario_anim_counter = 0

    def reset_clouds(self):
        self.clouds = []
        for _ in range(4):
            self.spawn_cloud()

    def spawn_cloud(self):
        """Spawn a small white cloud in the background layer."""
        h = WIN_HEIGHT - 60
        y = random.randint(40, h - GROUND_HEIGHT - 120)
        self.clouds.append({"x": WIN_WIDTH + 40, "y": y})

    def draw_static_world(self):
        """Background image, parallax clouds, and ground."""
        self.canvas.delete("background")
        self.canvas.delete("ground")

        # parallax background image
        if self.bg_image_tk:
            w = WIN_WIDTH
            x = -self.bg_offset % w
            self.canvas.create_image(x, 0, image=self.bg_image_tk, anchor="nw", tags="background")
            self.canvas.create_image(x - w, 0, image=self.bg_image_tk, anchor="nw", tags="background")

        # move clouds
        new_clouds = []
        for c in self.clouds:
            c["x"] -= PIPE_SPEED * 0.6
            if c["x"] > -60:
                new_clouds.append(c)
        self.clouds = new_clouds
        if random.random() < 0.02:
            self.spawn_cloud()

        # draw clouds
        for c in self.clouds:
            x = c["x"]
            y = c["y"]
            self.canvas.create_oval(
                x - 18, y - 10, x + 18, y + 10,
                fill="#f5f5ff",
                outline="#b0b0ff",
                width=1,
                tags="background",
            )
            self.canvas.create_oval(
                x - 8, y - 14, x + 12, y + 6,
                fill="#ffffff",
                outline="",
                tags="background",
            )

        # tiled ground texture with its own parallax offset
        if self.ground_img_tk:
            ground_y = (WIN_HEIGHT - 60) - GROUND_HEIGHT
            w = self.ground_tile_width
            start_x = -self.ground_offset % w
            x = start_x
            while x < WIN_WIDTH:
                self.canvas.create_image(
                    x,
                    ground_y,
                    image=self.ground_img_tk,
                    anchor="nw",
                    tags="ground",
                )
                x += w

    def draw_scanlines(self):
        """Fake CRT scanlines."""
        self.canvas.delete("scan")
        h = WIN_HEIGHT - 60
        for y in range(0, h, 4):
            self.canvas.create_line(
                0, y, WIN_WIDTH, y,
                fill="#000000",
                stipple="gray25",
                tags="scan",
            )

    def draw_lives_ui(self):
        """3D life orbs in the top-left."""
        self.canvas.delete("lives")

        x_start = 20
        y = 24
        radius = 8
        spacing = 26

        for i in range(3):
            x = x_start + i * spacing

            self.canvas.create_oval(
                x - radius, y - radius, x + radius, y + radius,
                fill="#401030",
                outline="#200010",
                width=2,
                tags="lives",
            )

            if i < self.lives:
                self.canvas.create_oval(
                    x - radius + 2, y - radius + 2, x + radius - 2, y + radius - 2,
                    fill="#ff206e",
                    outline="",
                    tags="lives",
                )
                self.canvas.create_oval(
                    x - radius + 3, y - radius + 1, x, y,
                    fill="#ffe0f0",
                    outline="",
                    tags="lives",
                )

    def draw_score_ui(self):
        """Score and highscore under lives."""
        self.canvas.delete("scoreui")

        x = 20
        y = 48

        self.canvas.create_text(
            x, y,
            anchor="nw",
            text=f"Score: {self.score}",
            fill="#ffffff",
            font=("Consolas", 14, "bold"),
            tags="scoreui",
        )

        self.canvas.create_text(
            x, y + 18,
            anchor="nw",
            text=f"Highscore: {self.highscore}",
            fill="#ffea00",
            font=("Consolas", 14, "bold"),
            tags="scoreui",
        )

    def draw_intro_screen(self):
        """Intro overlay prompting player to start."""
        w = WIN_WIDTH
        h = WIN_HEIGHT - 60

        self.canvas.delete("overlay")

        self.canvas.create_rectangle(
            0, 0, w, h,
            fill="#000000",
            stipple="gray50",
            outline="",
            tags="overlay",
        )

        self.canvas.create_text(
            w // 2,
            h // 2 - 20,
            text="FLAPPY MARIO",
            fill="#ffea00",
            font=("Consolas", 28, "bold"),
            tags="overlay",
        )

        self.canvas.create_text(
            w // 2,
            h // 2 + 20,
            text="Press SPACE to start",
            fill="#ffffff",
            font=("Consolas", 18, "bold"),
            tags="overlay",
        )

    # ---------- GAME CONTROL ----------

    def start_game(self):
        if self.running:
            return
        self.reset_game_state_only()
        self.running = True
        self.mario_state = "run"
        self.set_status("Running")
        self.root.after(UPDATE_MS, self.game_loop)
        self.root.after(PIPE_INTERVAL, self.spawn_pipe)

    def reset_game_state_only(self):
        self.score = 0
        self.lives = 3
        self.mario_x = WIN_WIDTH // 4
        self.mario_y = (WIN_HEIGHT - 60) // 2
        self.mario_vel = 0
        self.pipes = []
        self.bg_offset = 0
        self.ground_offset = 0
        self.mario_state = "idle"
        self.mario_frame_index = 0
        self.mario_anim_counter = 0
        self.reset_clouds()

    def reset_game(self):
        self.running = False
        self.show_intro = True
        self.reset_game_state_only()

        self.canvas.delete("all")
        self.draw_static_world()
        self.draw_all()
        self.draw_scanlines()
        self.draw_lives_ui()
        self.draw_score_ui()
        self.draw_intro_screen()
        self.set_status("Ready")
        self.intro_loop()

    def set_status(self, text):
        self.status_label.configure(text=text)
        self.root.update_idletasks()

    # ---------- INPUT ----------

    def on_key_press(self, event):
        if event.keysym in ("space", "Up"):
            if self.show_intro and not self.running:
                self.canvas.delete("overlay")
                self.show_intro = False
                self.start_game()
            elif not self.running:
                self.start_game()
            else:
                self.flap()

    def flap(self):
        self.mario_vel = FLAP_STRENGTH
        self.mario_state = "flap"
        self.mario_frame_index = 0
        self.mario_anim_counter = 0

    # ---------- INTRO LOOP (MOVING CLOUDS) ----------

    def intro_loop(self):
        """Animate background and clouds while on intro screen."""
        if not self.show_intro or self.running:
            return

        self.bg_offset += PIPE_SPEED * 0.15
        self.ground_offset += PIPE_SPEED * 0.09
        self.draw_all()
        self.draw_scanlines()
        self.draw_intro_screen()
        self.root.after(UPDATE_MS, self.intro_loop)

    # ---------- GAME LOOP ----------

    def update_mario_animation(self):
        """Advance Mario animation frame based on current state."""
        self.mario_anim_counter += 1
        if self.mario_anim_counter < 4:
            return
        self.mario_anim_counter = 0

        if self.mario_state == "idle":
            frames = self.mario_idle_frames
        elif self.mario_state == "flap":
            frames = self.mario_flap_frames
        else:
            frames = self.mario_run_frames

        if not frames:
            return

        self.mario_frame_index = (self.mario_frame_index + 1) % len(frames)

        # when flap finishes one loop, go back to run
        if self.mario_state == "flap" and self.mario_frame_index == 0:
            self.mario_state = "run"

    def game_loop(self):
        if not self.running:
            return

        self.mario_vel += GRAVITY
        self.mario_y += self.mario_vel

        # parallax: background fastest, ground slower
        self.bg_offset += PIPE_SPEED * 0.3
        self.ground_offset += PIPE_SPEED * 0.18

        for pipe in self.pipes:
            pipe["x"] -= PIPE_SPEED

        self.pipes = [p for p in self.pipes if p["x"] + PIPE_WIDTH > 0]

        if self.check_collision():
            self.handle_life_loss()
            return

        for pipe in self.pipes:
            if not pipe.get("scored") and pipe["x"] + PIPE_WIDTH < self.mario_x:
                pipe["scored"] = True
                self.score += 1
                if self.score > self.highscore:
                    self.highscore = self.score

        # choose default state based on motion if not flapping
        if self.mario_state != "flap":
            if self.mario_vel > 1:
                self.mario_state = "run"
            else:
                self.mario_state = "idle"

        self.update_mario_animation()
        self.draw_all()
        self.root.after(UPDATE_MS, self.game_loop)

    def spawn_pipe(self):
        if not self.running:
            return

        gap_center = random.randint(120, (WIN_HEIGHT - 60) - GROUND_HEIGHT - 120)
        self.pipes.append({"x": WIN_WIDTH + 20, "gap_y": gap_center})
        self.root.after(PIPE_INTERVAL, self.spawn_pipe)

    # ---------- COLLISION & LIVES ----------

    def handle_life_loss(self):
        self.lives -= 1
        if self.lives > 0:
            self.mario_y = (WIN_HEIGHT - 60) // 2
            self.mario_vel = 0
            self.pipes = []
            self.canvas.delete("pipes")
            self.draw_all()
            self.draw_lives_ui()
            self.draw_score_ui()
            self.set_status(f"Lives left: {self.lives}")
            self.root.after(600, self.game_loop)
        else:
            new_record = self.score >= self.highscore
            if new_record:
                self.highscore = self.score
            self.game_over(new_record=new_record)

    def check_collision(self):
        top_limit = 0 + self.mario_radius
        bottom_limit = (WIN_HEIGHT - 60) - GROUND_HEIGHT - self.mario_radius
        if self.mario_y < top_limit or self.mario_y > bottom_limit:
            return True

        for pipe in self.pipes:
            x = pipe["x"]
            gap_y = pipe["gap_y"]
            half_gap = PIPE_GAP // 2

            top_rect = (x, 0, x + PIPE_WIDTH, gap_y - half_gap)
            bottom_rect = (
                x,
                gap_y + half_gap,
                x + PIPE_WIDTH,
                (WIN_HEIGHT - 60),
            )

            if self.circle_rect_collision(self.mario_x, self.mario_y, self.mario_radius, top_rect):
                return True
            if self.circle_rect_collision(self.mario_x, self.mario_y, self.mario_radius, bottom_rect):
                return True

        return False

    @staticmethod
    def circle_rect_collision(cx, cy, r, rect):
        rx1, ry1, rx2, ry2 = rect
        closest_x = max(rx1, min(cx, rx2))
        closest_y = max(ry1, min(cy, ry2))
        dx = cx - closest_x
        dy = cy - closest_y
        return dx * dx + dy * dy < r * r

    # ---------- DRAWING ----------

    def draw_all(self):
        self.canvas.delete("pipes")
        self.canvas.delete("mario")

        self.draw_static_world()

        for pipe in self.pipes:
            x = pipe["x"]
            gap_y = pipe["gap_y"]
            half_gap = PIPE_GAP // 2

            top_y2 = gap_y - half_gap
            bot_y1 = gap_y + half_gap
            bottom_limit = (WIN_HEIGHT - 60)

            def draw_pipe_segment(y1, y2):
                # main body
                self.canvas.create_rectangle(
                    x,
                    y1,
                    x + PIPE_WIDTH,
                    y2,
                    fill="#00d0a0",
                    outline="#004040",
                    width=2,
                    tags="pipes",
                )
                # left shadow
                self.canvas.create_rectangle(
                    x,
                    y1,
                    x + PIPE_WIDTH * 0.25,
                    y2,
                    fill="#008060",
                    outline="",
                    tags="pipes",
                )
                # right highlight
                self.canvas.create_rectangle(
                    x + PIPE_WIDTH * 0.70,
                    y1,
                    x + PIPE_WIDTH,
                    y2,
                    fill="#55ffd0",
                    outline="",
                    tags="pipes",
                )
                # inner vertical stripe
                self.canvas.create_rectangle(
                    x + PIPE_WIDTH * 0.40,
                    y1,
                    x + PIPE_WIDTH * 0.55,
                    y2,
                    fill="#66ffe0",
                    outline="",
                    tags="pipes",
                )
                # top cap
                cap_h = 16
                self.canvas.create_rectangle(
                    x - 4,
                    y1 - cap_h,
                    x + PIPE_WIDTH + 4,
                    y1,
                    fill="#00ffbf",
                    outline="#004040",
                    width=2,
                    tags="pipes",
                )
                # cap shading
                self.canvas.create_rectangle(
                    x - 4,
                    y1 - cap_h,
                    x + PIPE_WIDTH * 0.3,
                    y1,
                    fill="#009070",
                    outline="",
                    tags="pipes",
                )
                self.canvas.create_rectangle(
                    x + PIPE_WIDTH * 0.5,
                    y1 - cap_h,
                    x + PIPE_WIDTH + 4,
                    y1,
                    fill="#66ffe0",
                    outline="",
                    tags="pipes",
                )

            # top pipe (grows downward)
            draw_pipe_segment(0, top_y2)

            # bottom pipe (grows upward)
            draw_pipe_segment(bot_y1, bottom_limit)

        # draw Mario current frame
        if self.mario_state == "idle":
            frames = self.mario_idle_frames
        elif self.mario_state == "flap":
            frames = self.mario_flap_frames
        else:
            frames = self.mario_run_frames

        if frames:
            frame = frames[self.mario_frame_index % len(frames)]
            self.canvas.create_image(
                self.mario_x,
                self.mario_y,
                image=frame,
                tags="mario",
            )

        self.draw_lives_ui()
        self.draw_score_ui()

    # ---------- GAME OVER ----------

    def game_over(self, new_record=False):
        self.running = False
        self.set_status("Game Over")
        self.save_highscore()

        w = WIN_WIDTH
        h = WIN_HEIGHT - 60

        self.canvas.create_rectangle(
            0, 0, w, h,
            fill="#6a0dad",
            stipple="gray50",
            outline="",
            tags="overlay",
        )

        text_x = w // 2
        text_y = h // 2

        self.canvas.create_text(
            text_x + 3, text_y + 3,
            text="GAME OVER",
            fill="#300020",
            font=("Consolas", 32, "bold"),
            tags="overlay",
        )
        self.canvas.create_text(
            text_x, text_y,
            text="GAME OVER",
            fill="#ff206e",
            font=("Consolas", 32, "bold"),
            tags="overlay",
        )
        self.canvas.create_text(
            text_x - 2, text_y - 2,
            text="GAME OVER",
            fill="#ffe0f0",
            font=("Consolas", 32, "bold"),
            tags="overlay",
        )

        self.canvas.create_text(
            text_x, text_y + 40,
            text=f"Score: {self.score}",
            fill="#ffea00",
            font=("Consolas", 20, "bold"),
            tags="overlay",
        )

        self.canvas.create_text(
            text_x, text_y + 64,
            text=f"Highscore: {self.highscore}",
            fill="#ffffff",
            font=("Consolas", 16, "bold"),
            tags="overlay",
        )

        if new_record:
            self.canvas.create_text(
                text_x, text_y - 40,
                text="New Highscore! Congratulations!",
                fill="#ffea00",
                font=("Consolas", 18, "bold"),
                tags="overlay",
            )

    # ---------- MAIN ----------

    def run(self):
        self.reset_game()
        self.root.mainloop()


if __name__ == "__main__":
    app = FlappyMarioApp()
    app.run()

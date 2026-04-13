"""
Generate stylized poster & backdrop images for all movies using Pillow.
Usage: python manage.py generate_posters
       python manage.py generate_posters --overwrite
"""

import os
import io
import math
from django.core.management.base import BaseCommand
from django.core.files.base import ContentFile
from cinema.models import Movie

try:
    from PIL import Image, ImageDraw, ImageFont, ImageFilter
    PILLOW_OK = True
except ImportError:
    PILLOW_OK = False

# Genre → (bg_color, accent_color)
GENRE_COLORS = {
    'hành động': ('#0f172a', '#ef4444'),
    'kinh dị':   ('#0a0a0a', '#7c3aed'),
    'hài':       ('#422006', '#f59e0b'),
    'tình cảm':  ('#1a0533', '#ec4899'),
    'gia đình':  ('#052e16', '#22c55e'),
    'phiêu lưu': ('#172554', '#3b82f6'),
    'tâm lý':    ('#1c1917', '#a8a29e'),
    'lịch sử':   ('#292524', '#d97706'),
    'cổ tích':   ('#2e1065', '#a78bfa'),
    'hoạt hình': ('#ecfeff', '#06b6d4'),
    'viễn tưởng':('#030712', '#6ee7b7'),
}

RATING_COLORS = {
    'P':   '#22c55e',
    'C13': '#f59e0b',
    'C16': '#f97316',
    'C18': '#ef4444',
}

# Try Windows system fonts, fall back gracefully
def _load_font(size):
    candidates = [
        'C:/Windows/Fonts/arial.ttf',
        'C:/Windows/Fonts/arialbd.ttf',
        '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',
        '/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf',
    ]
    for path in candidates:
        if os.path.exists(path):
            try:
                return ImageFont.truetype(path, size)
            except Exception:
                continue
    return ImageFont.load_default()


def _get_genre_colors(genre_str: str):
    genre_lower = genre_str.lower()
    for key, colors in GENRE_COLORS.items():
        if key in genre_lower:
            return colors
    return ('#0f172a', '#6366f1')  # default indigo


def _hex_to_rgb(hex_color: str):
    h = hex_color.lstrip('#')
    return tuple(int(h[i:i+2], 16) for i in (0, 2, 4))


def _draw_gradient(draw, width, height, color1_rgb, color2_rgb, direction='vertical'):
    """Draw a smooth gradient background."""
    for i in range(height):
        t = i / height
        r = int(color1_rgb[0] * (1 - t) + color2_rgb[0] * t)
        g = int(color1_rgb[1] * (1 - t) + color2_rgb[1] * t)
        b = int(color1_rgb[2] * (1 - t) + color2_rgb[2] * t)
        draw.line([(0, i), (width, i)], fill=(r, g, b))


def _draw_film_strip(draw, y, width, accent_rgb):
    """Draw decorative film strip at the top."""
    strip_h = 24
    draw.rectangle([0, y, width, y + strip_h], fill=(*accent_rgb, 60))
    hole_w, hole_h, gap = 18, 12, 26
    x = 10
    while x < width:
        draw.rounded_rectangle([x, y + 6, x + hole_w, y + 6 + hole_h], radius=3, fill=(0, 0, 0, 120))
        x += hole_w + gap


def generate_poster(movie) -> bytes:
    """Generate a 400×600 poster image for a movie. Returns PNG bytes."""
    W, H = 400, 600
    bg_hex, accent_hex = _get_genre_colors(movie.genre)
    bg_rgb = _hex_to_rgb(bg_hex)
    accent_rgb = _hex_to_rgb(accent_hex)
    # Slightly lighter version of bg
    bg2_rgb = tuple(min(255, c + 30) for c in bg_rgb)

    img = Image.new('RGB', (W, H), bg_rgb)
    draw = ImageDraw.Draw(img, 'RGBA')

    # Background gradient
    _draw_gradient(draw, W, H, bg2_rgb, bg_rgb)

    # Accent glow circle (decorative)
    glow_size = 300
    glow = Image.new('RGBA', (glow_size, glow_size), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    for r in range(glow_size // 2, 0, -1):
        alpha = int(60 * (1 - r / (glow_size // 2)))
        gd.ellipse(
            [glow_size // 2 - r, glow_size // 2 - r,
             glow_size // 2 + r, glow_size // 2 + r],
            fill=(*accent_rgb, alpha)
        )
    img.paste(glow, (W // 2 - glow_size // 2, H // 2 - glow_size // 2), glow)

    # Film strip top
    _draw_film_strip(draw, 12, W, accent_rgb)

    # Accent line
    draw.rectangle([0, H - 6, W, H], fill=(*accent_rgb, 220))

    # Cinema icon (simple projector symbol)
    cx, cy = W // 2, 180
    draw.ellipse([cx - 50, cy - 50, cx + 50, cy + 50], outline=(*accent_rgb, 180), width=3)
    draw.ellipse([cx - 20, cy - 20, cx + 20, cy + 20], fill=(*accent_rgb, 200))
    draw.polygon([(cx + 55, cy - 20), (cx + 55, cy + 20), (cx + 90, cy + 35), (cx + 90, cy - 35)],
                 fill=(*accent_rgb, 160))

    # CinemaX watermark top-right
    font_sm = _load_font(13)
    draw.text((W - 90, 20), 'CINEMAXVN', font=font_sm, fill=(*accent_rgb, 180))

    # Year badge
    font_year = _load_font(16)
    year_str = str(movie.release_date.year)
    draw.rounded_rectangle([W // 2 - 30, 250, W // 2 + 30, 278], radius=4,
                            fill=(*accent_rgb, 60), outline=(*accent_rgb, 180), width=1)
    draw.text((W // 2, 264), year_str, font=font_year, fill='white', anchor='mm')

    # Movie title — word wrap
    font_title = _load_font(28)
    font_title_sm = _load_font(22)
    title = movie.title
    max_w = W - 40
    # Try big font first, fall back to smaller
    for font_t in [font_title, font_title_sm]:
        words = title.split()
        lines = []
        current = ''
        for word in words:
            test = (current + ' ' + word).strip()
            bbox = draw.textbbox((0, 0), test, font=font_t)
            if bbox[2] - bbox[0] <= max_w:
                current = test
            else:
                if current:
                    lines.append(current)
                current = word
        if current:
            lines.append(current)
        if len(lines) <= 3:
            break

    title_y = 300
    for line in lines[:3]:
        draw.text((W // 2, title_y), line, font=font_t, fill='white', anchor='mm',
                  stroke_width=2, stroke_fill=(*bg_rgb, 200))
        title_y += 40

    # Genre + Duration
    font_info = _load_font(14)
    info_text = f'{movie.genre}  ·  {movie.duration_formatted}'
    draw.text((W // 2, title_y + 15), info_text, font=font_info,
              fill=(*accent_rgb, 200), anchor='mm')

    # Rating badge bottom-left
    rating_hex = RATING_COLORS.get(movie.rating, '#6b7280')
    rating_rgb = _hex_to_rgb(rating_hex)
    draw.rounded_rectangle([16, H - 50, 64, H - 16], radius=6,
                            fill=(*rating_rgb, 220))
    font_rat = _load_font(16)
    draw.text((40, H - 33), movie.rating, font=font_rat, fill='white', anchor='mm')

    # Director bottom-right
    if movie.director:
        font_dir = _load_font(12)
        director_short = movie.director[:25]
        draw.text((W - 16, H - 33), f'Đạo diễn: {director_short}',
                  font=font_dir, fill=(200, 200, 200, 160), anchor='rm')

    buf = io.BytesIO()
    img.save(buf, format='JPEG', quality=88)
    return buf.getvalue()


def generate_backdrop(movie) -> bytes:
    """Generate a 1280×720 backdrop image for a movie. Returns JPEG bytes."""
    W, H = 1280, 720
    bg_hex, accent_hex = _get_genre_colors(movie.genre)
    bg_rgb = _hex_to_rgb(bg_hex)
    accent_rgb = _hex_to_rgb(accent_hex)
    bg2_rgb = tuple(min(255, c + 20) for c in bg_rgb)

    img = Image.new('RGB', (W, H), bg_rgb)
    draw = ImageDraw.Draw(img, 'RGBA')

    # Horizontal gradient
    for i in range(W):
        t = i / W
        r = int(bg2_rgb[0] * (1 - t) + bg_rgb[0] * t)
        g = int(bg2_rgb[1] * (1 - t) + bg_rgb[1] * t)
        b = int(bg2_rgb[2] * (1 - t) + bg_rgb[2] * t)
        draw.line([(i, 0), (i, H)], fill=(r, g, b))

    # Large glow
    glow_r = 350
    for r_val in range(glow_r, 0, -4):
        alpha = int(40 * (1 - r_val / glow_r))
        draw.ellipse([200 - r_val, H // 2 - r_val, 200 + r_val, H // 2 + r_val],
                     fill=(*accent_rgb, alpha))

    # Film strip decorations
    _draw_film_strip(draw, 0, W, accent_rgb)
    _draw_film_strip(draw, H - 24, W, accent_rgb)

    # Title — large
    font_big = _load_font(72)
    font_med = _load_font(56)
    words = movie.title.split()
    lines, current = [], ''
    max_w = W - 100
    for f in [font_big, font_med]:
        lines, current = [], ''
        for word in words:
            test = (current + ' ' + word).strip()
            bbox = draw.textbbox((0, 0), test, font=f)
            if bbox[2] - bbox[0] <= max_w:
                current = test
            else:
                if current:
                    lines.append(current)
                current = word
        if current:
            lines.append(current)
        font_use = f
        if len(lines) <= 2:
            break

    ty = H // 2 - (len(lines) * 80) // 2
    for line in lines[:2]:
        draw.text((80, ty), line, font=font_use, fill='white',
                  stroke_width=3, stroke_fill=(*bg_rgb, 230))
        ty += 85

    # Sub info
    font_sub = _load_font(24)
    sub = f'{movie.genre}  ·  {movie.duration_formatted}  ·  {movie.release_date.year}'
    draw.text((82, ty + 10), sub, font=font_sub, fill=(*accent_rgb, 220))

    # Director
    if movie.director:
        font_dir2 = _load_font(18)
        draw.text((82, ty + 48), f'Đạo diễn: {movie.director}',
                  font=font_dir2, fill=(180, 180, 180, 180))

    # Accent side stripe
    draw.rectangle([0, 0, 6, H], fill=(*accent_rgb, 200))

    # CinemaX logo bottom right
    font_logo = _load_font(20)
    draw.text((W - 20, H - 45), 'CINEMAXVN', font=font_logo,
              fill=(*accent_rgb, 160), anchor='rm')

    buf = io.BytesIO()
    img.save(buf, format='JPEG', quality=85)
    return buf.getvalue()


class Command(BaseCommand):
    help = 'Generate poster & backdrop images for all movies using Pillow'

    def add_arguments(self, parser):
        parser.add_argument('--overwrite', action='store_true',
                            help='Overwrite existing poster/backdrop images')

    def handle(self, *args, **options):
        if not PILLOW_OK:
            self.stderr.write(self.style.ERROR(
                'Pillow is not installed. Run: pip install pillow'
            ))
            return

        overwrite = options['overwrite']
        movies = Movie.objects.all().order_by('release_date')
        total = movies.count()
        self.stdout.write(f'🎨 Generating images for {total} movies...\n')

        done = 0
        for movie in movies:
            changed = False

            # Poster
            if not movie.poster or overwrite:
                try:
                    data = generate_poster(movie)
                    filename = f"{movie.slug}_poster.jpg"
                    movie.poster.save(filename, ContentFile(data), save=False)
                    changed = True
                except Exception as e:
                    self.stderr.write(f'  ⚠ Poster error for "{movie.title}": {e}')

            # Backdrop
            if not movie.backdrop or overwrite:
                try:
                    data = generate_backdrop(movie)
                    filename = f"{movie.slug}_backdrop.jpg"
                    movie.backdrop.save(filename, ContentFile(data), save=False)
                    changed = True
                except Exception as e:
                    self.stderr.write(f'  ⚠ Backdrop error for "{movie.title}": {e}')

            if changed:
                movie.save(update_fields=['poster', 'backdrop'])
                done += 1
                self.stdout.write(f'  ✓ [{done}/{total}] {movie.title}')

        self.stdout.write(self.style.SUCCESS(
            f'\n✅ Hoàn tất! Đã tạo ảnh cho {done} phim.'
        ))

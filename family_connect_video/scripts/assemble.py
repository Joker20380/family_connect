import argparse
import hashlib
import json
import math
import os
import pathlib
import shutil
import subprocess
import wave

import imageio_ffmpeg
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = pathlib.Path(__file__).resolve().parents[1]
CONFIG = json.loads((ROOT / 'config/episode.json').read_text())
DIALOGUE = json.loads((ROOT / 'config/dialogue.json').read_text())
FFMPEG = os.environ.get('FFMPEG') or shutil.which('ffmpeg') or imageio_ffmpeg.get_ffmpeg_exe()


def run(command, **kwargs):
    return subprocess.run(command, cwd=ROOT, check=True, **kwargs)


def font(size, bold=False):
    return ImageFont.truetype(str(ROOT / CONFIG['fonts']['bold' if bold else 'regular']), size)


def centered(draw, text, y_position, size, fill, bold=False, spacing=8):
    face = font(size, bold)
    bounds = draw.multiline_textbbox((0, 0), text, font=face, spacing=spacing, align='center')
    draw.multiline_text(((540 - bounds[2]) / 2, y_position), text, font=face, fill=fill, spacing=spacing, align='center')


def brand_mark(draw, center, size, background):
    center_x, center_y = center
    def polygon(points, color):
        draw.polygon([(center_x + (horizontal - 50) * size / 100, center_y + (vertical - 50) * size / 100) for horizontal, vertical in points], fill=color)
    polygon([(50, 3), (90, 25), (90, 77), (50, 99), (10, 77), (10, 25)], '#98F7D8')
    polygon([(50, 12), (18, 30), (18, 73), (50, 91), (82, 73), (82, 30)], background)
    polygon([(23, 36), (50, 20), (50, 99), (23, 81)], '#8DEBCD')
    polygon([(55, 50), (60, 50), (60, 65), (55, 65)], '#C1FFE9')
    polygon([(50, 12), (82, 30), (82, 36), (50, 19)], '#255E4E')


def background():
    vertical, horizontal = np.mgrid[0:960, 0:540]
    glow = np.maximum(0, 1 - np.sqrt(((horizontal - 270) / 520) ** 2 + ((vertical - 400) / 780) ** 2))
    base = np.array([14, 33, 33])
    color = base + glow[:, :, None] * np.array([15, 36, 31])
    return Image.fromarray(color.astype('uint8')).convert('RGBA')


def overlay(seconds, variant):
    insert_start = CONFIG['shots'][5]['start']
    end_start = CONFIG['shots'][6]['start']
    canvas = Image.new('RGBA', (540, 960)) if seconds < insert_start else background()
    draw = ImageDraw.Draw(canvas)
    ink, mint, cream = ('#' + CONFIG['colors'][name] for name in ('deep', 'mint', 'cream'))
    if seconds < insert_start:
        gradient = Image.new('RGBA', canvas.size)
        gradient_draw = ImageDraw.Draw(gradient)
        for line in range(250):
            gradient_draw.line((0, line, 540, line), fill=(12, 29, 28, round(165 * (1 - line / 250))))
        canvas = Image.alpha_composite(canvas, gradient)
        draw = ImageDraw.Draw(canvas)
        if variant == 'B' and seconds < CONFIG['shots'][0]['end']:
            centered(draw, CONFIG['copy']['opening_b'], 125, 29, cream, True, 9)
        elif seconds < CONFIG['shots'][0]['end']:
            centered(draw, CONFIG['copy']['call_title'], 127, 37, cream, True)
        elif CONFIG['shots'][2]['start'] <= seconds < CONFIG['shots'][3]['start']:
            draw.rounded_rectangle((123, 123, 417, 168), radius=20, fill=(17, 46, 45, 230), outline=mint, width=1)
            centered(draw, CONFIG['copy']['fantasy'], 136, 17, mint, True)
        elif CONFIG['shots'][3]['start'] + 0.6 <= seconds < CONFIG['shots'][4]['start']:
            centered(draw, CONFIG['copy']['pause'], 130, 19, cream, True)
        active = next((line for line in DIALOGUE if line['start'] <= seconds < line['end']), None)
        if active:
            draw.rounded_rectangle((25, 744, 515, 893), radius=24, fill=(13, 33, 33, 238))
            draw.rounded_rectangle((45, 765, 49, 789), radius=2, fill=mint if active['track'] == 'mother' else '#EDB48B')
    elif seconds < end_start:
        brand_mark(draw, (270, 141), 60, '#20453F')
        centered(draw, CONFIG['copy']['insert_heading'], 202, 25, cream, True)
        draw.rounded_rectangle((38, 264, 502, 790), radius=26, fill='#1B3634', outline='#B9A47C', width=2)
        if not CONFIG['recording']['path']:
            draw.rounded_rectangle((154, 303, 386, 338), radius=12, fill='#D6A75F')
            centered(draw, 'МЕСТО ДЛЯ ВСТАВКИ', 312, 14, ink, True)
            draw.rounded_rectangle((223, 383, 317, 453), radius=12, outline='#98F7D8', width=3)
            draw.polygon([(259, 401), (259, 435), (285, 418)], fill=mint)
            centered(draw, CONFIG['copy']['placeholder'], 495, 26, cream, True, 10)
            centered(draw, 'Это заглушка,\nне экран приложения.', 611, 19, '#C7D3C7', spacing=7)
            centered(draw, 'Нужна настоящая запись · 6 секунд', 729, 17, '#C4B28F')
        progress = (seconds - insert_start) / (end_start - insert_start)
        draw.rounded_rectangle((75, 833, 465, 837), radius=2, fill='#42635A')
        draw.rounded_rectangle((75, 833, 76 + 389 * progress, 837), radius=2, fill=mint)
    else:
        progress = min(1, (seconds - end_start) / CONFIG['motion']['end_ease_duration'])
        for radius in (170, 214):
            draw.ellipse((270 - radius, 342 - radius, 270 + radius, 342 + radius), outline=(79, 125, 105, 50), width=1)
        brand_mark(draw, (270, 337 - progress * 8), 112, '#20453F')
        centered(draw, CONFIG['copy']['brand'], 455, 42, cream, True)
        draw.line((233, 538, 307, 538), fill=mint, width=3)
        centered(draw, CONFIG['copy']['cta'], 581, 32, cream, True, 10)
        centered(draw, 'ТЫ ЖЕ ПРОГРАММИСТ · ЭПИЗОД 01', 805, 14, '#B3C9BB')
    draw.text((28, 38), 'FC / 01', font=font(15, True), fill=mint)
    draw.text((260, 40), CONFIG['copy']['draft_label'], font=font(12, True), fill=cream)
    draw.text((28, 922), 'ТЫ ЖЕ ПРОГРАММИСТ', font=font(12, True), fill='#E3D8C6')
    footer = variant + ' / 24s' if seconds < CONFIG['shots'][0]['end'] else '24s / 9:16'
    draw.text((440, 922), footer, font=font(12), fill='#E3D8C6')
    return canvas


def timecode(seconds, ass=False):
    total = round(seconds * (100 if ass else 1000))
    divisor = 100 if ass else 1000
    hours, remainder = divmod(total, 3600 * divisor)
    minutes, remainder = divmod(remainder, 60 * divisor)
    whole, fraction = divmod(remainder, divisor)
    return f'{hours}:{minutes:02}:{whole:02}.{fraction:02}' if ass else f'{hours:02}:{minutes:02}:{whole:02},{fraction:03}'


def subtitles(profile):
    directory = ROOT / 'output' / 'subtitles'
    directory.mkdir(parents=True, exist_ok=True)
    for track in ('all', 'mother', 'son'):
        selected = [line for line in DIALOGUE if track == 'all' or line['track'] == track]
        text = '\n\n'.join(f"{index}\n{timecode(line['start'])} --> {timecode(line['end'])}\n{line['speaker']}: {line['text']}" for index, line in enumerate(selected, 1)) + '\n'
        (directory / f'{track}.srt').write_text(text, encoding='utf-8')
    text = '''[Script Info]
ScriptType: v4.00+
PlayResX: 540
PlayResY: 960
WrapStyle: 2
ScaledBorderAndShadow: yes
[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Body,DejaVu Sans,30,&H00DDEBF4,&H00DDEBF4,&H00212E2E,&H00212E2E,-1,0,0,0,100,100,0,0,1,0,0,5,20,20,70,1
Style: Speaker,DejaVu Sans,16,&H00D8F798,&H00D8F798,&H00212E2E,&H00212E2E,-1,0,0,0,100,100,0,0,1,0,0,7,20,20,70,1
[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
'''
    for line in DIALOGUE:
        start, end = timecode(line['start'], True), timecode(line['end'], True)
        body = line['text'].replace('\n', r'\N')
        text += f"Dialogue: 0,{start},{end},Body,,0,0,0,,{{\\pos(270,834)}}{body}\n"
        text += f"Dialogue: 1,{start},{end},Speaker,,0,0,0,,{{\\pos(61,767)}}{line['speaker'].upper()}\n"
    destination = ROOT / 'build' / profile / 'subtitles.ass'
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(text, encoding='utf-8')
    shutil.copy2(destination, directory / 'all.ass')
    return destination


def effects():
    if not CONFIG['audio']['generate_effects']:
        destination = ROOT / CONFIG['audio']['effects']
        if not destination.is_file():
            raise FileNotFoundError(destination)
        return destination
    sample_rate = CONFIG['audio']['sample_rate']
    signal = np.zeros(round(CONFIG['duration'] * sample_rate), dtype=np.float64)
    rng = np.random.default_rng(42)
    def tone(start, duration, frequencies, volume, noise=False):
        samples = round(duration * sample_rate)
        time = np.arange(samples) / sample_rate
        envelope = np.sin(np.linspace(0, math.pi, samples)) ** 2
        wave_data = sum(np.sin(math.tau * frequency * time) for frequency in frequencies) / len(frequencies)
        if noise:
            wave_data = np.convolve(rng.normal(size=samples), np.ones(24) / 24, mode='same')
        offset = round(start * sample_rate)
        signal[offset:offset + samples] += wave_data * envelope * volume
    for event in CONFIG['sound_events']:
        tone(**event)
    destination = ROOT / CONFIG['audio']['effects']
    destination.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(destination), 'wb') as audio:
        audio.setnchannels(2)
        audio.setsampwidth(2)
        audio.setframerate(sample_rate)
        stereo = np.repeat(signal[:, None], 2, axis=1)
        audio.writeframes((np.clip(stereo, -1, 1) * 32767).astype('<i2').tobytes())
    return destination


def source_frame(seconds, variant, profile, keys=False):
    fps = CONFIG['profiles'][profile]['fps']
    shot_variant = variant if seconds < CONFIG['shots'][0]['end'] else 'A'
    frame = 1 + round(seconds * fps)
    return ROOT / 'build' / profile / ('keys' if keys else shot_variant) / f'{shot_variant}_{frame:04d}.png'


def composite(seconds, variant, profile, keys=False):
    spec = CONFIG['profiles'][profile]
    layer = overlay(seconds, variant).resize((spec['width'], spec['height']), Image.Resampling.LANCZOS)
    if seconds < CONFIG['shots'][5]['start']:
        source = source_frame(seconds, variant, profile, keys)
        with Image.open(source) as image:
            if image.size != layer.size:
                raise ValueError(f'Unexpected 3D size: {source}: {image.size}')
            layer = Image.alpha_composite(image.convert('RGBA'), layer)
    if CONFIG['recording']['path'] and CONFIG['shots'][5]['start'] <= seconds < CONFIG['shots'][5]['end']:
        index = 1 + round((seconds - CONFIG['shots'][5]['start']) * spec['fps'])
        recording = Image.open(ROOT / 'build' / profile / 'recording' / f'{index:04d}.png').convert('RGBA')
        scale = spec['width'] / 540
        layer.alpha_composite(recording, (round(42 * scale), round(270 * scale)))
    return layer.convert('RGB')


def prepare_recording(profile):
    recording = CONFIG['recording']
    if not recording['path']:
        return
    path = ROOT / recording['path']
    if not path.is_file():
        raise FileNotFoundError(path)
    spec = CONFIG['profiles'][profile]
    scale = spec['width'] / 540
    width, height = round(456 * scale), round(510 * scale)
    destination = ROOT / 'build' / profile / 'recording'
    destination.mkdir(parents=True, exist_ok=True)
    run([FFMPEG, '-y', '-ss', str(recording['source_start']), '-i', str(path), '-t', str(recording['duration']), '-an', '-vf', f'fps={spec["fps"]},scale={width}:{height}:force_original_aspect_ratio=decrease,pad={width}:{height}:(ow-iw)/2:(oh-ih)/2:color=0x1B3634,setsar=1', str(destination / '%04d.png')], stdout=subprocess.DEVNULL)


def keys(profile):
    ass = subtitles(profile)
    directory = ROOT / 'build' / profile / 'contact'
    directory.mkdir(parents=True, exist_ok=True)
    images = []
    for index, seconds in enumerate(CONFIG['keyframes']):
        image = composite(seconds, 'A', profile, keys=True)
        original = directory / f'raw_{index}.png'
        destination = directory / f'key_{index}.png'
        image.save(original)
        filters = f'setpts=PTS+{seconds}/TB,ass={ass.relative_to(ROOT)}:fontsdir=assets/fonts'
        run([FFMPEG, '-v', 'error', '-y', '-i', str(original), '-vf', filters, '-frames:v', '1', '-update', '1', str(destination)])
        images.append(Image.open(destination).convert('RGB'))
    sheet = Image.new('RGB', (1200, 1220), '#102A29')
    draw = ImageDraw.Draw(sheet)
    draw.text((25, 20), 'ТЫ ЖЕ ПРОГРАММИСТ / FAMILY CONNECT', font=font(27, True), fill='#F4EBDD')
    draw.text((25, 62), 'v001 · A · 24 секунды · EEVEE · без голосов / с заглушкой интерфейса', font=font(17), fill='#98F7D8')
    for index, (image, seconds) in enumerate(zip(images, CONFIG['keyframes'])):
        horizontal = 20 + (index % 4) * 296
        vertical = 110 + (index // 4) * 550
        sheet.paste(image.resize((276, 491), Image.Resampling.LANCZOS), (horizontal, vertical))
        draw.text((horizontal + 4, vertical + 501), f'{index + 1:02} / {seconds:04.1f} с', font=font(19, True), fill='#F4EBDD')
    sheet.save(ROOT / 'output/contact_sheet.jpg', quality=94)
    opening = composite(CONFIG['keyframes'][0], 'B', profile, keys=True)
    opening_path = directory / 'raw_B.png'
    opening.save(opening_path)
    filters = f'setpts=PTS+{CONFIG["keyframes"][0]}/TB,ass={ass.relative_to(ROOT)}:fontsdir=assets/fonts'
    run([FFMPEG, '-v', 'error', '-y', '-i', str(opening_path), '-vf', filters, '-frames:v', '1', '-update', '1', str(ROOT / 'output/opening_B.png')])
    shutil.copy2(directory / 'key_2.png', ROOT / 'output/key_fantasy.png')
    shutil.copy2(directory / 'key_4.png', ROOT / 'output/key_reaction.png')
    shutil.copy2(directory / 'key_7.png', ROOT / 'output/key_end.png')
    print('CONTACT_COMPLETE', ROOT / 'output/contact_sheet.jpg')


def assemble(profile):
    spec = CONFIG['profiles'][profile]
    fps = spec['fps']
    prepare_recording(profile)
    ass = subtitles(profile)
    effect_path = effects()
    for variant in ('A', 'B'):
        destination = ROOT / 'build' / profile / f'edit_{variant}'
        destination.mkdir(parents=True, exist_ok=True)
        for index in range(round(CONFIG['duration'] * fps)):
            seconds = index / fps
            path = destination / f'{index + 1:04d}.png'
            if variant == 'B' and seconds >= CONFIG['shots'][0]['end']:
                if path.exists():
                    path.unlink()
                os.link(ROOT / 'build' / profile / 'edit_A' / path.name, path)
            else:
                composite(seconds, variant, profile).save(path)
        command = [FFMPEG, '-y', '-hide_banner', '-threads', '4', '-framerate', str(fps), '-i', str(destination / '%04d.png'), '-i', str(effect_path)]
        voices = [ROOT / CONFIG['audio'][track] for track in ('mother', 'son') if CONFIG['audio'][track]]
        for voice in voices:
            command.extend(['-i', str(voice)])
        filters = f'[0:v]ass={ass.relative_to(ROOT)}:fontsdir=assets/fonts,setsar=1[v];'
        sources = ''.join(f'[{index}:a]' for index in range(1, len(voices) + 2))
        filters += f'{sources}amix=inputs={len(voices) + 1}:normalize=0,alimiter=limit=0.89,apad,atrim=duration={CONFIG["duration"]}[a]'
        output = ROOT / 'output' / f'family_connect_{variant}_{profile}.mp4'
        command.extend(['-filter_complex_threads', '2', '-filter_complex', filters, '-map', '[v]', '-map', '[a]', '-t', str(CONFIG['duration']), '-c:v', 'libx264', '-preset', CONFIG['render']['preset'], '-crf', str(CONFIG['render']['crf']), '-pix_fmt', 'yuv420p', '-r', str(fps), '-c:a', 'aac', '-b:a', '160k', '-movflags', '+faststart', '-metadata', 'title=' + CONFIG['title'] + ' — ' + variant + ' — ЧЕРНОВИК', str(output)])
        with open(ROOT / 'build' / profile / f'encode_{variant}.log', 'w') as log:
            run(command, stdout=log, stderr=log)
        print('VIDEO_COMPLETE', output, flush=True)


def validate(profile):
    spec = CONFIG['profiles'][profile]
    reports = []
    hashes = {}
    for variant in ('A', 'B'):
        path = ROOT / 'output' / f'family_connect_{variant}_{profile}.mp4'
        frame_bytes = spec['width'] * spec['height'] * 3
        decoder = subprocess.Popen([FFMPEG, '-v', 'error', '-i', str(path), '-map', '0:v:0', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        means = []
        while raw := decoder.stdout.read(frame_bytes):
            assert len(raw) == frame_bytes, 'Truncated decoded frame'
            means.append(float(np.frombuffer(raw, dtype=np.uint8).mean()))
        assert decoder.wait() == 0, decoder.stderr.read().decode()
        frame_count = len(means)
        assert frame_count == round(CONFIG['duration'] * spec['fps']), frame_count
        assert min(means) > 5, 'Black frame'
        assert spec['width'] * 16 == spec['height'] * 9
        result = run([FFMPEG, '-hide_banner', '-i', str(path), '-af', 'astats=metadata=1:reset=0', '-vn', '-f', 'null', '-'], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        log = result.stderr.decode('utf-8', errors='replace')
        (ROOT / 'build' / profile / f'validate_{variant}.log').write_text(log)
        assert 'Duration: 00:00:24.00' in log
        assert f'{spec["width"]}x{spec["height"]}' in log and 'SAR 1:1 DAR 9:16' in log
        assert f'{spec["fps"]} fps' in log
        assert 'Audio: aac' in log
        reports.append({'variant': variant, 'file': str(path.relative_to(ROOT)), 'frames': frame_count,
                        'duration_seconds': frame_count / spec['fps'], 'width': spec['width'], 'height': spec['height'],
                        'fps': spec['fps'], 'min_frame_mean': min(means), 'decode': 'PASS',
                        'audio': 'AAC stereo, procedural effects only; mother/son missing' if not CONFIG['audio']['mother'] and not CONFIG['audio']['son'] else 'AAC stereo with configured stems',
                        'sha256': hashlib.sha256(path.read_bytes()).hexdigest()})
        hashes[variant] = [hashlib.sha256((ROOT / 'build' / profile / f'edit_{variant}' / f'{index + 1:04d}.png').read_bytes()).hexdigest() for index in range(round(CONFIG['shots'][0]['end'] * spec['fps']), frame_count)]
    assert hashes['A'] == hashes['B'], 'Common editorial body differs'
    result = {'status': 'PASS', 'same_common_body_from_seconds': CONFIG['shots'][0]['end'], 'videos': reports,
              'voices': CONFIG['audio']['voice_status'], 'real_recording': CONFIG['recording']['path'], 'logo': 'Copied Android brand vector; exact polygon paths'}
    (ROOT / 'output/validation.json').write_text(json.dumps(result, indent=2, ensure_ascii=False))
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('mode', choices=['keys', 'assemble', 'validate'])
    parser.add_argument('--profile', choices=CONFIG['profiles'], default='draft')
    arguments = parser.parse_args()
    {'keys': keys, 'assemble': assemble, 'validate': validate}[arguments.mode](arguments.profile)

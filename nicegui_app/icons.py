"""Рисунки культур для кнопок, поле рисунка 64 × 64."""

PETALS = "".join(f'<ellipse cx="32" cy="11" rx="4.6" ry="10" transform="rotate({a} 32 32)"/>' for a in range(0, 360, 30))

ICONS = {
    "winter_wheat": (
        '<path d="M31 63 V24 h2 V63 Z"/>'
        '<path d="M32 19 C27 13 28 6 32 1 C36 6 37 13 32 19 Z"/>'
        '<path d="M32 30 C34 21 40 17 46 17 C46 25 41 29 32 30 Z"/>'
        '<path d="M32 30 C30 21 24 17 18 17 C18 25 23 29 32 30 Z"/>'
        '<path d="M32 41 C34 32 40 28 46 28 C46 36 41 40 32 41 Z"/>'
        '<path d="M32 41 C30 32 24 28 18 28 C18 36 23 40 32 41 Z"/>'
        '<path d="M32 52 C34 43 40 39 46 39 C46 47 41 51 32 52 Z"/>'
        '<path d="M32 52 C30 43 24 39 18 39 C18 47 23 51 32 52 Z"/>'
    ),
    "winter_barley": (
        '<path d="M32 62 V22 M32 20 V2 M23 24 L15 5 M41 24 L49 5 M20 36 L9 18 M44 36 L55 18" fill="none" stroke="#1F1A17" stroke-width="2.4" stroke-linecap="round"/>'
        '<path d="M32 33 C34 24 39 21 43 21 C43 29 40 32 32 33 Z"/>'
        '<path d="M32 33 C30 24 25 21 21 21 C21 29 24 32 32 33 Z"/>'
        '<path d="M32 45 C34 36 39 33 44 33 C44 41 40 44 32 45 Z"/>'
        '<path d="M32 45 C30 36 25 33 20 33 C20 41 24 44 32 45 Z"/>'
    ),
    "sunflower": PETALS + '<circle cx="32" cy="32" r="14.5" fill="#74B87E"/><circle cx="32" cy="32" r="11.5"/>',
}

import xml.etree.ElementTree as ET

from update_profile import ASSETS, write_svg, label

def tile(x, y, w, h):
    return f'<rect x="{x+.5}" y="{y+.5}" width="{w-1}" height="{h-1}" rx="12" fill="#171423" stroke="#493461"/>'

badges = [
    ("Pernambuco, Brasil", "M8 3H20V7H24V17H20V21H16V25H12V21H8V17H4V7H8Z M11 9H17V14H11Z"),
    ("Dev Full Stack", "M2 5H26V21H2Z M5 8H23V17H5Z M0 23H28V26H0Z"),
    ("Sempre aprendendo", "M0 11L14 4L28 11L14 18Z M5 16L14 21L23 16V21L14 26L5 21Z"),
    ("Movido a Coca gelada", "M7 2H21V5H24V24H21V27H7V24H4V5H7Z M7 12H21V15H7Z"),
]
bar = ""
for i, (text, path) in enumerate(badges):
    x = i * 239 + 8
    bar += tile(x, 2, 225, 39)
    bar += f'<path transform="translate({x+13} 10) scale(.78)" fill="#c789f8" fill-rule="evenodd" d="{path}"/>'
    bar += label(x + 42, 27, text, 15)
write_svg("quick.svg", 960, 44, "Pernambuco, Brasil · Dev Full Stack · Sempre aprendendo · Movido a Coca gelada", bar)

stack = [
    ("HTML", "5", "#e9664b"), ("CSS", "3", "#5ba5f4"), ("JavaScript", "JS", "#eace6d"),
    ("TypeScript", "TS", "#5ba5f4"), ("React", "Rx", "#72dafa"), ("Next.js", "N", "#f0e4ff"),
    ("Node.js", "JS", "#87d68f"), ("Python", "Py", "#eace6d"), ("C#", "C#", "#c889f8"),
    ("PostgreSQL", "Pg", "#7eb8ff"), ("Supabase", "Sb", "#7ae4bc"), ("Git", "Gt", "#f2947a"),
]
grid = ""
for i, (text, icon, color) in enumerate(stack):
    x, y = 10 + i % 6 * 81, 6 + i // 6 * 70
    grid += tile(x, y, 72, 61)
    grid += (f'<g><animateTransform attributeName="transform" type="translate" '
             f'values="0 0;0 -2;0 0;0 0" begin="{i*.22:.2f}s" dur="5s" repeatCount="indefinite"/>'
             f'<path d="M{x+24} {y+8}h24v3h3v23h-3v3h-24v-3h-3v-23h3z" fill="{color}"/>'
             + label(x + (31 if len(icon) == 1 else 27), y + 28, icon, 13, "#151222", 800) + "</g>")
    grid += f'<text x="{x+36}" y="{y+51}" text-anchor="middle" fill="#dcd4e9" font-family="system-ui,sans-serif" font-size="10">{text}</text>'
write_svg("stack.svg", 500, 140, "HTML, CSS, JavaScript, TypeScript, React, Next.js, Node.js, Python, C#, PostgreSQL, Supabase e Git", grid)
write_svg("divider.svg", 960, 24, "Divisória luminosa",
          '<defs><linearGradient id="line"><stop stop-color="#c786fb" stop-opacity="0"/>'
          '<stop offset=".5" stop-color="#ab69f4"/><stop offset="1" stop-color="#c786fb" stop-opacity="0"/>'
          '</linearGradient></defs><path d="M3 18H129L150 11H340L354 15H594L617 9H801L821 18H957" '
          'fill="none" stroke="url(#line)"/><rect width="5" height="5" fill="#d6a2fc">'
          '<animateMotion path="M3 16H129L150 9H340L354 13H594L617 7H801L821 16H957" '
          'dur="8s" repeatCount="indefinite"/></rect>')
icons = {
    "darkbot": ("#a788ff", "M14 23H50V27H54V42H49V47H43V42H22V47H15V42H10V27H14Z M19 29V34H14V38H19V43H23V38H28V34H23V29Z M39 32H43V36H39Z M46 37H50V41H46Z"),
    "darktype": ("#e1a3ff", "M10 19H54V45H10Z M14 23V41H50V23Z M18 27H22V31H18Z M25 27H29V31H25Z M32 27H36V31H32Z M39 27H46V31H39Z M20 35H44V38H20Z"),
    "botflix": ("#86d0ff", "M10 17H54V47H10Z M15 22V42H49V22Z M27 26H33V29H39V32H45V34H39V37H33V40H27Z"),
}
for name, (color, path) in icons.items():
    write_svg(name+".svg", 64, 64, name, tile(0, 0, 64, 64) +
              f'<path d="{path}" fill="{color}" fill-rule="evenodd"><animateTransform '
              'attributeName="transform" type="translate" values="0 0;0 -2;0 0;0 0" '
              'dur="4s" repeatCount="indefinite"/></path>')
for name, title, width in [("github", "GitHub", 110), ("linkedin", "LinkedIn", 119),
                           ("portfolio", "Portfólio", 123), ("email", "E-mail", 110)]:
    write_svg(name+".svg", width, 36, title, tile(0, 0, width, 36)
              + '<path d="M11 18l5-5 5 5-5 5z" fill="#c789f8"/>' + label(29, 23, title, 14, weight=600))
for item in ASSETS.glob("*.svg"):
    ET.parse(item)


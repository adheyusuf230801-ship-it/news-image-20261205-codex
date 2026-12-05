"""Deterministic, standard-library newspaper raster; no external assets."""
import struct
import zlib
import math
import os
import sys

W = H = 1024
PAPER = (247, 243, 232)
INK = (0, 0, 0)
RED = (187, 40, 40)
BLUE = (31, 63, 99)
GOLD = (224, 176, 54)
WHITE = (255, 253, 245)
# Five columns, seven rows. Each slash delimits one bitmap row.
GLYPHS = {
 'A':'01110/10001/10001/11111/10001/10001/10001',
 'B':'11110/10001/10001/11110/10001/10001/11110',
 'C':'01111/10000/10000/10000/10000/10000/01111',
 'D':'11110/10001/10001/10001/10001/10001/11110',
 'E':'11111/10000/10000/11110/10000/10000/11111',
 'F':'11111/10000/10000/11110/10000/10000/10000',
 'G':'01111/10000/10000/10111/10001/10001/01111',
 'H':'10001/10001/10001/11111/10001/10001/10001',
 'I':'11111/00100/00100/00100/00100/00100/11111',
 'J':'00111/00010/00010/00010/10010/10010/01100',
 'K':'10001/10010/10100/11000/10100/10010/10001',
 'L':'10000/10000/10000/10000/10000/10000/11111',
 'M':'10001/11011/10101/10101/10001/10001/10001',
 'N':'10001/11001/10101/10011/10001/10001/10001',
 'O':'01110/10001/10001/10001/10001/10001/01110',
 'P':'11110/10001/10001/11110/10000/10000/10000',
 'Q':'01110/10001/10001/10001/10101/10010/01101',
 'R':'11110/10001/10001/11110/10100/10010/10001',
 'S':'01111/10000/10000/01110/00001/00001/11110',
 'T':'11111/00100/00100/00100/00100/00100/00100',
 'U':'10001/10001/10001/10001/10001/10001/01110',
 'V':'10001/10001/10001/10001/10001/01010/00100',
 'W':'10001/10001/10001/10101/10101/10101/01010',
 'X':'10001/10001/01010/00100/01010/10001/10001',
 'Y':'10001/10001/01010/00100/00100/00100/00100',
 'Z':'11111/00001/00010/00100/01000/10000/11111',
 '0':'01110/10001/10011/10101/11001/10001/01110',
 '1':'00100/01100/00100/00100/00100/00100/01110',
 '2':'01110/10001/00001/00010/00100/01000/11111',
 '3':'11110/00001/00001/01110/00001/00001/11110',
 '4':'00010/00110/01010/10010/11111/00010/00010',
 '5':'11111/10000/10000/11110/00001/00001/11110',
 '6':'01110/10000/10000/11110/10001/10001/01110',
 '7':'11111/00001/00010/00100/01000/01000/01000',
 '8':'01110/10001/10001/01110/10001/10001/01110',
 '9':'01110/10001/10001/01111/00001/00001/01110',
 '.':'00000/00000/00000/00000/00000/00110/00110',
 ',':'00000/00000/00000/00000/00110/00110/00100',
 ':':'00000/00110/00110/00000/00110/00110/00000',
 ';':'00000/00110/00110/00000/00110/00110/00100',
 '-':'00000/00000/00000/11111/00000/00000/00000',
 "'":'00110/00110/00100/00000/00000/00000/00000',
 '!':'00100/00100/00100/00100/00100/00000/00100',
 '?':'01110/10001/00001/00010/00100/00000/00100',
 '/':'00001/00001/00010/00100/01000/10000/10000',
 '(':'00010/00100/01000/01000/01000/00100/00010',
 ')':'01000/00100/00010/00010/00010/00100/01000',
 ' ':'00000/00000/00000/00000/00000/00000/00000',
 '$':'00100/01111/10100/01110/00101/11110/00100',
}
canvas = bytearray(PAPER * (W * H))
occupied = []


def rect(x, y, w, h, color=INK):
    assert 0 <= x <= x+w <= W and 0 <= y <= y+h <= H
    row = bytes(color) * w
    for yy in range(y, y+h):
        start = (yy * W + x) * 3
        canvas[start:start+w*3] = row


def polygon(points, color=INK):
    # Integer scanlines and a fixed even/odd fill rule.
    for y in range(min(p[1] for p in points), max(p[1] for p in points)+1):
        cuts = []
        for a, b in zip(points, points[1:] + points[:1]):
            if (a[1] <= y < b[1]) or (b[1] <= y < a[1]):
                cuts.append(a[0] + (y-a[1])*(b[0]-a[0])/(b[1]-a[1]))
        cuts.sort()
        for i in range(0, len(cuts)-1, 2):
            left, right = math.ceil(cuts[i]), math.ceil(cuts[i+1])
            if right > left:
                rect(left, y, right-left, 1, color)


def circle(x, y, r, color=INK):
    for dy in range(-r, r+1):
        dx = math.isqrt(r*r-dy*dy)
        rect(x-dx, y+dy, dx*2+1, 1, color)


def star(x, y, r, color=GOLD, points=5, inner=0.43):
    vertices = []
    for i in range(points*2):
        angle = -math.pi/2 + i*math.pi/points
        radius = r if i % 2 == 0 else r*inner
        vertices.append((round(x+math.cos(angle)*radius), round(y+math.sin(angle)*radius)))
    polygon(vertices, color)


def width(s, scale):
    return (6*len(s)-1)*scale if s else 0


def reserve(box, label):
    x, y, w, h = box
    assert 0 <= x < x+w <= W and 0 <= y < y+h <= H, label
    for (a, b, c, d), other in occupied:
        assert not (x < a+c and a < x+w and y < b+d and b < y+h), (label, other)
    occupied.append((box, label))


def text(s, x, y, scale, zone, color=INK):
    assert s.isascii() and s == s.upper()
    tw, th = width(s, scale), 7*scale
    a, b, c, d = zone
    assert a <= x and b <= y and x+tw <= a+c and y+th <= b+d, s
    reserve((x, y, tw, th), s)
    for i, ch in enumerate(s):
        for yy, row in enumerate(GLYPHS[ch].split('/')):
            for xx, bit in enumerate(row):
                if bit == '1':
                    rect(x+i*6*scale+xx*scale, y+yy*scale, scale, scale, color)


def lines(content, x, y, scale, zone, gap=5):
    for i, line in enumerate(content):
        text(line, x, y+i*(7*scale+gap), scale, zone)


def centered(s, y, scale, zone):
    text(s, zone[0]+(zone[2]-width(s, scale))//2, y, scale, zone)


def building(x, y, w, h, columns=5):
    polygon([(x,y+15),(x+w//2,y),(x+w,y+15)])
    rect(x+5, y+18, w-10, h-25)
    for i in range(columns):
        cx = x+14+i*(w-28)//max(1,columns-1)
        rect(cx-3, y+23, 6, h-34, PAPER)
    rect(x, y+h-6, w, 6)


def ballot(x, y, w=49):
    polygon([(x,y+13),(x+12,y+4),(x+w,y+4),(x+w-10,y+13)], GOLD)
    rect(x, y+14, w-10, 27)
    rect(x+7, y+19, w-24, 2, PAPER)
    polygon([(x+14,y-9),(x+32,y-9),(x+36,y+9),(x+18,y+9)], PAPER)
    rect(x+21, y-4, 3, 8)
    rect(x+24, y+1, 6, 3)


# Masthead and the oversized, unmistakable edition date.
rect(24, 13, 976, 5)
centered('THE WORLD', 28, 6, (24,20,976,52))
centered('SATURDAY 5 DECEMBER 2026', 91, 4, (24,80,976,45))
rect(24, 140, 976, 2)
rect(24, 148, 976, 1)

# Lead: all type stays left of a reserved courthouse illustration.
lead = (40,184,646,230)
lines(['FORT HOOD FIRING', 'SQUAD TODAY'], 40, 193, 4, lead, 10)
rect(40, 277, 95, 5, RED)
lines(['SUPREME COURT REFUSES TO STOP IT;',
       'FIRST U.S. MILITARY EXECUTION', 'IN 65 YEARS'], 40, 302, 2, lead, 9)
text('NIDAL HASAN CONVICTED OF KILLING 13 IN 2009 ATTACK', 40, 382, 2, lead)
reserve((718,180,266,238), 'COURTHOUSE ART')
rect(838, 188, 3, 72)
rect(841, 188, 82, 43, WHITE)
for yy in range(188,231,7):
    rect(841, yy, 82, 3, RED)
rect(841, 188, 35, 23, BLUE)
for yy in (193,200,207):
    for xx in (846,855,864):
        rect(xx, yy, 2, 2, WHITE)
building(733, 257, 232, 143, 6)
rect(725, 405, 248, 5)
rect(24, 429, 976, 3)

# Two international panels.
rect(511, 450, 2, 240)
left = (40,462,451,134)
right = (535,462,449,134)
lines(['KIM ENDS', 'CHINA VISIT'],40,462,4,left,5)
lines(['FIRST STATE VISIT CLOSES AFTER',
       '21-GUN SALUTE AND TWO MEETINGS', 'WITH XI'],40,538,2,left,4)
lines(['UKRAINE HITS', 'RUSSIA DEEP'],535,462,4,right,5)
lines(['KYIV STRIKES EXPLOSIVES PLANT,',
       'INTEL CENTRE AND SEAPORT;', 'ZELENSKYY SEEKS INTERCEPTORS'],535,538,2,right,4)
reserve((40,604,451,77), 'CHINA AND NORTH KOREA ART')
# Low skyline behind flags, with clear silhouettes.
for x,y,w in [(43,657,38),(87,642,29),(123,650,46),(175,635,30),
              (212,647,48),(267,653,33),(308,639,30),(346,648,39),(393,657,90)]:
    rect(x,y,w,680-y)
rect(83,605,3,63)
rect(86,605,123,48,RED)
star(104,619,9)
for x,y in [(121,611),(130,619),(130,631),(120,639)]:
    star(x,y,3)
rect(287,605,3,63)
rect(290,605,123,48,BLUE)
rect(290,612,123,34,WHITE)
rect(290,616,123,26,RED)
circle(316,629,12,WHITE)
star(316,629,11,RED)
reserve((535,604,449,77), 'UKRAINE SKYLINE ART')
for x,y,w in [(538,648,42),(588,631,32),(628,652,49),(685,639,30),
              (724,645,37),(770,624,43),(821,649,33),(863,633,48),(919,650,60)]:
    rect(x,y,w,680-y)
star(652,629,25,RED,9,0.47)
star(652,629,13,GOLD,7,0.50)
star(881,620,19,RED,8,0.43)
star(881,620,10,GOLD,7,0.50)
rect(24,700,976,2)

# Three compact briefs, each with its own lower illustration area.
rect(349,718,1,214)
rect(674,718,1,214)
z1,z2,z3 = (40,720,294,141),(365,720,294,141),(690,720,294,141)
lines(['EISENKOT TO', 'FORM ISRAEL', 'GOVERNMENT'],40,723,3,z1,5)
lines(['PRESIDENT TASKS', 'EX-GENERAL AFTER', 'DEADLOCKED ELECTION'],40,805,2,z1,4)
lines(["SPAIN'S RIGHT", 'WINS'],365,723,3,z2,5)
lines(['PP AND VOX PROJECTED', 'TO FORM COALITION', 'WITH 186 SEATS'],365,789,2,z2,4)
lines(['NOBEL CHAIR', 'OUSTED'],690,723,3,z3,5)
lines(['NORWAY DROPS PEACE', 'PRIZE CHAIR IN FIRST', 'SUCH MOVE IN 125 YEARS'],690,789,2,z3,4)
reserve((40,867,294,65),'PARLIAMENT AND BALLOT ART')
building(48,870,172,58,7)
ballot(260,882,53)
reserve((365,867,294,65),'SPAIN FLAG AND BALLOT ART')
rect(388,869,3,61)
rect(391,869,101,52,RED)
rect(391,882,101,26,GOLD)
ballot(565,887,58)
reserve((690,855,294,77),'NOBEL MEDAL ART')
polygon([(802,856),(823,856),(843,892),(825,901)],BLUE)
polygon([(845,856),(866,856),(843,901),(825,892)],RED)
circle(834,905,24,INK)
circle(834,905,21,GOLD)
circle(834,905,15,INK)
circle(834,905,13,GOLD)
# Stylized relief profile, kept flat like the rest of the artwork.
polygon([(831,895),(838,895),(841,900),(845,903),(840,906),
         (840,911),(831,911),(828,916),(823,916),(828,908),(827,901)],INK)

# The three exact ticker items wrap inside independent footer columns.
rect(24,949,976,3)
f1,f2,f3 = (30,964,300,48),(367,964,290,48),(700,964,294,48)
for content,zone in [(['GUKESH DRAWS GAME 9','IN GENEVA'], f1),
                     (['BITCOIN SLIDES','BELOW $46,000'], f2),
                     (['CUBA CONDEMNS JET','OVER HAVANA'], f3)]:
    for i,line in enumerate(content):
        centered(line,971+i*22,2,zone)
circle(346,989,3)
circle(677,989,3)


def chunk(kind, data):
    return (struct.pack('>I',len(data)) + kind + data +
            struct.pack('>I',zlib.crc32(kind+data) & 0xffffffff))


def main():
    scanlines = b''.join(b'\x00'+canvas[y*W*3:(y+1)*W*3] for y in range(H))
    png = (b'\x89PNG\r\n\x1a\n' +
           chunk(b'IHDR',struct.pack('>IIBBBBB',W,H,8,2,0,0,0)) +
           chunk(b'IDAT',zlib.compress(scanlines,9)) + chunk(b'IEND',b''))
    out = os.environ.get('MAKEFUN_OUTPUT_DIR','/output')
    os.makedirs(out,exist_ok=True)
    path = os.path.join(out,'entry.png')
    with open(path,'wb') as target:
        target.write(png)
    print('WROTE ' + path)
    print('LAYOUT CHECK: ALL TEXT IN BOUNDS; NO TEXT OR ART-ZONE OVERLAPS')


if __name__ == '__main__':
    main()

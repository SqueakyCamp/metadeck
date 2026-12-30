#!/usr/bin/env python3
"""Subdivisions + 10 largest cities per country -> site/geo/<CC>.json and cache/geo/regions.json (names per country, for content).
Natural Earth 10m admin-1 (public domain); BD, ID, LB from geoBoundaries (open licences, attribution on the More page); city positions GeoNames (CC BY)."""
import collections, json, re, sys, unicodedata
from pathlib import Path
import shapefile
from shapely import coverage_simplify, set_precision
from shapely.geometry import shape, mapping, MultiPolygon
from shapely.ops import unary_union
ROOT = Path(__file__).resolve().parent.parent; G = ROOT / 'cache/geo'; OUT = ROOT / 'site/geo'
LABEL = dict(RO='Counties', GR='Regions', IT='Regions', TR='Provinces', ID='Provinces', BD='Divisions', TW='Counties and cities', CH='Cantons', CZ='Regions', LB='Governorates',
             PL='Voivodeships', GE='Regions', BG='Provinces', FR='Departments', JP='Prefectures', MX='States', PE='Regions', NZ='Regions', IN='States and territories')
CITIES = dict(
    RO='Bucharest|Cluj-Napoca|Iaşi|Constanţa|Timişoara|Braşov|Craiova|Galaţi|Oradea|Ploieşti', GR='Athens|Thessaloníki|Pátra|Irákleion|Lárisa|Volos|Ioánnina|Chalkída|Tríkala|Sérres',
    IT='Rome|Milan|Naples|Turin|Palermo|Genoa|Bologna|Florence|Bari|Catania', TR='Istanbul|Ankara|İzmir|Bursa|Antalya|Konya|Adana|Şanlıurfa|Gaziantep|Mersin',
    ID='Jakarta|Surabaya|Bandung|Medan|Semarang|Palembang|Makassar|Batam|Pekanbaru|Bandar Lampung', BD='Dhaka|Chattogram|Khulna|Rajshahi|Sylhet|Rangpur|Mymensingh|Barishal|Comilla|Bogura',
    TW='New Taipei City|Taichung|Kaohsiung|Taipei|Taoyuan|Tainan|Hsinchu|Keelung|Chiayi City|Changhua', CH='Zürich|Geneva|Basel|Lausanne|Bern|Winterthur|Luzern|Sankt Gallen|Lugano|Biel/Bienne',
    CZ='Prague|Brno|Ostrava|Pilsen|Liberec|Olomouc|České Budějovice|Hradec Králové|Ústí nad Labem|Pardubice', LB='Beirut|Tripoli|Sidon|Tyre|Nabatîyé et Tahta|Zahlé|Jounieh|Baalbek|Aley|Byblos',
    PL='Warsaw|Kraków|Wrocław|Łódź|Poznań|Gdańsk|Szczecin|Lublin|Bydgoszcz|Białystok', GE='Tbilisi|Batumi|Kutaisi|Rustavi|Sokhumi|Gori|Zugdidi|Poti|Ts’khinvali|Khashuri',
    BG='Sofia|Plovdiv|Varna|Burgas|Stara Zagora|Ruse|Pleven|Sliven|Dobrich|Shumen', FR='Paris|Marseille|Lyon|Toulouse|Nice|Nantes|Montpellier|Strasbourg|Bordeaux|Lille',
    JP='Tokyo|Yokohama|Osaka|Nagoya|Sapporo|Fukuoka|Kawasaki|Kobe|Kyoto|Saitama', MX='Mexico City|Monterrey|Guadalajara|Puebla|Toluca|Tijuana|León de los Aldama|Ciudad Juárez|Santiago de Querétaro|Torreón',
    PE='Lima|Arequipa|Trujillo|Chiclayo|Piura|Huancayo|Cusco|Iquitos|Pucallpa|Chimbote', NZ='Auckland|Christchurch|Wellington|Hamilton|Tauranga|Dunedin|Palmerston North|New Plymouth|Napier|Rotorua',
    IN='Delhi|Mumbai|Kolkata|Bengaluru|Chennai|Hyderabad|Ahmedabad|Surat|Pune|Jaipur')
CNAME = {'Iaşi': 'Iași', 'Constanţa': 'Constanța', 'Timişoara': 'Timișoara', 'Braşov': 'Brașov', 'Galaţi': 'Galați', 'Ploieşti': 'Ploiești', 'Thessaloníki': 'Thessaloniki', 'Pátra': 'Patras', 'Irákleion': 'Heraklion', 'Lárisa': 'Larissa',
         'Ioánnina': 'Ioannina', 'Chalkída': 'Chalcis', 'Tríkala': 'Trikala', 'Sérres': 'Serres', 'Comilla': 'Cumilla', 'New Taipei City': 'New Taipei', 'Chiayi City': 'Chiayi', 'Luzern': 'Lucerne', 'Sankt Gallen': 'St. Gallen', 'Pilsen': 'Plzeň',
         'Nabatîyé et Tahta': 'Nabatieh', 'Ts’khinvali': 'Tskhinvali', 'León de los Aldama': 'León', 'Santiago de Querétaro': 'Querétaro'}
NAMES = {'BD': {'Rajshani': 'Rajshahi', 'Chittagong': 'Chattogram', 'Barisal': 'Barishal'},
         'LB': {'Beyrouth': 'Beirut', 'Liban-Nord': 'North', 'Mont-Liban': 'Mount Lebanon', 'Liban-Sud': 'South', 'Nabatîyé': 'Nabatieh', 'Béqaa': 'Beqaa', 'Aakkâr': 'Akkar'},
         'ID': {'Bangka-Belitung Islands': 'Bangka Belitung', 'Special Region of Yogyakarta': 'Yogyakarta', 'Jakarta Special Capital Region': 'Jakarta'},
         'GR': {'Centre Macedonia': 'Central Macedonia', 'West Macedonia': 'Western Macedonia', 'East Macedonia and Thrace': 'Eastern Macedonia and Thrace', 'West Greece': 'Western Greece'},
         'CH': {'Grisons': 'Graubünden'}, 'CZ': {'Plzeň-': 'Plzeň', 'Central Bohemian': 'Central Bohemia', 'South Bohemian': 'South Bohemia', 'South Moravian': 'South Moravia'}, 'PL': {'Podlaskie': 'Podlaskie'},
         'PE': {'Cusco Departament': 'Cusco', 'Huanuco': 'Huánuco'}, 'MX': {'Mexico': 'Mexico City'}, 'FR': {'Pyrenees-Atlantics': 'Pyrénées-Atlantiques'}, 'IN': {'Dadra and Nagar Haveli and Daman and Diu': 'Dadra & Nagar Haveli, Daman & Diu', 'Andaman and Nicobar Islands': 'Andaman and Nicobar'},
         'BG': {}, 'TW': {}}
ITR = {'Lombardia': 'Lombardy', 'Piemonte': 'Piedmont', 'Toscana': 'Tuscany', 'Sardegna': 'Sardinia', 'Trentino-Alto Adige': 'Trentino-South Tyrol', "Valle d'Aosta": 'Aosta Valley', 'Apulia': 'Puglia', 'Friuli-Venezia Giulia': 'Friuli Venezia Giulia'}
slug = lambda s: re.sub(r'[^a-z0-9]+', '-', unicodedata.normalize('NFD', s.replace('ı', 'i').replace('ł', 'l').replace('Ł', 'L')).encode('ascii', 'ignore').decode().lower()).strip('-')

def natural_earth():
    r = shapefile.Reader(str(G / 'ne_10m_admin_1_states_provinces'), encoding='utf-8'); o = collections.defaultdict(list); A = {'FRA': 'FR', 'TWN': 'TW'}
    for i, rec in enumerate(r.iterRecords()):
        d = rec.as_dict(); c = A.get(d['adm0_a3']) or d['iso_a2']
        if c in LABEL and c not in ('BD', 'ID', 'LB') and (d['name'] or '').strip(): o[c].append((d, shape(r.shape(i).__geo_interface__).buffer(0)))
    return o

def load():
    ne = natural_earth(); res = {}
    for c in LABEL:
        if c in ('BD', 'ID', 'LB'):
            f = json.loads((G / f'gb/{dict(BD="BGD", ID="IDN", LB="LBN")[c]}_ADM1.json').read_text())['features']
            res[c] = {'main': [(NAMES[c].get(x['properties']['shapeName'], x['properties']['shapeName']), shape(x['geometry']).buffer(0)) for x in f]}; continue
        rows = []
        for d, g in ne[c]:
            n = d['name_en'] or d['name']
            if c == 'FR' and d['type_en'] != 'Metropolitan department': continue
            if c == 'NZ' and re.search(r'Islands?|Snares', d['name']): continue
            if c == 'PE' and d['name'] == 'Lima Province': n = 'Lima'
            if c == 'GR' and d['name'] == 'Ayion Oros': n = 'Mount Athos'
            if c == 'BG' and d['name'] in ('Sofia', 'Grad Sofiya'): n = 'Sofia Province' if d['name'] == 'Sofia' else 'Sofia City'
            if c == 'TW' and re.match('Hsinchu|Chiayi', d['name']): n = d['name'] if 'City' in d['name'] else d['name'] + ' County'
            if c == 'MX' and d['name'] == 'México': n = 'State of Mexico'
            n = re.sub(r' (Prefecture|Voivodeship|Region|Department)$', '', n) if c in ('JP', 'PL', 'CZ', 'PE') else n
            rows.append((NAMES.get(c, {}).get(n, n), g, d['region']))
        if c == 'IT': rows = [(ITR.get(r, r), g, r) for n, g, r in rows]
        res[c] = {'main': merge([(n, g) for n, g, _ in rows])}
        if c == 'FR': res[c]['regions'] = merge([(r, g) for n, g, r in rows])
    return res

def merge(rows):
    d = collections.OrderedDict()
    for n, g in rows: d.setdefault(n, []).append(g)
    return [(n, unary_union(g)) for n, g in d.items()]

def rnd(g):
    m = mapping(g); f = lambda x: [round(x[0], 3), round(x[1], 3)] if isinstance(x[0], (int, float)) else [f(y) for y in x]
    return dict(type=m['type'], coordinates=f(m['coordinates']))

if __name__ == '__main__':
    OUT.mkdir(exist_ok=True); lv = load(); geo = collections.defaultdict(list); reg = {}
    for l in open(G / 'cities15000.txt'):
        f = l.split('\t'); geo[f[8]].append((f[1], float(f[4]), float(f[5]), int(f[14]), f[7]))
    for c, L in lv.items():
        out = dict(levels=[], cities=[])
        for k, rows in L.items():
            gs = [g for _, g in rows]; b = unary_union(gs).bounds; tol = max(b[2] - b[0], b[3] - b[1]) / 1600
            try: s = coverage_simplify(gs, tol)
            except Exception as e: print(c, k, 'plain simplify', e); s = [g.simplify(tol) for g in gs]
            fs = []
            for (n, g0), g in zip(rows, s):
                parts = list(g.geoms) if isinstance(g, MultiPolygon) else [g] if g.geom_type == 'Polygon' else [p for p in getattr(g, 'geoms', []) if 'Polygon' in p.geom_type]
                big = max(p.area for p in parts); parts = [p for p in parts if p.area > big * .002 or p.area > (tol * 6) ** 2]
                pt = max(parts, key=lambda p: p.area).representative_point()
                fs.append(dict(type='Feature', properties=dict(id=slug(n), n=n, p=[round(pt.y, 3), round(pt.x, 3)]), geometry=rnd(MultiPolygon(parts) if len(parts) > 1 else parts[0])))
            assert len({f['properties']['id'] for f in fs}) == len(fs), c
            out['levels'].append(dict(k=k, label=LABEL[c] if k == 'main' else 'Regions', geo=dict(type='FeatureCollection', features=sorted(fs, key=lambda f: f['properties']['n']))))
        reg[c] = {f['properties']['id']: f['properties']['n'] for f in out['levels'][0]['geo']['features']}
        for n in CITIES[c].split('|'):
            m = max((x for x in geo[c] if x[0] == n), key=lambda x: x[3], default=None)
            if not m: print('city?', c, n, [x[:4] for x in geo[c] if slug(x[0])[:4] == slug(n)[:4]][:5]); continue
            out['cities'].append(dict(n=CNAME.get(n, n), p=[round(m[1], 3), round(m[2], 3)]))
        (OUT / f'{c}.json').write_text(json.dumps(out, ensure_ascii=False, separators=(',', ':')))
        print(c, [(l['label'], len(l['geo']['features'])) for l in out['levels']], len(out['cities']), (OUT / f'{c}.json').stat().st_size // 1024, 'KB')
    (G / 'regions.json').write_text(json.dumps(reg, ensure_ascii=False, indent=0))

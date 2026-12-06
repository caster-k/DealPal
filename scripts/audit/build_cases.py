"""Curated query corpus; these are test inputs, never catalog imports or offers."""
import json
from pathlib import Path

GROUPS = {
    'smartphones': ('smartphone', '''samsung s25 ultra 12gb ram 256gb
s25
Samsung Galaxy A56 8GB RAM 256GB
OnePlus 13
Samsung Galaxy S24 Ultra
Samsung Galaxy S24
Samsung Galaxy S23 Ultra
Samsung Galaxy S23 FE
Samsung Galaxy S22 Ultra
Samsung Galaxy A55
Samsung Galaxy A54
Samsung Galaxy A35
Samsung Galaxy A25
Samsung Galaxy A15
Samsung Galaxy Z Fold6
Samsung Galaxy Z Flip6
iPhone 16 Pro Max
iPhone 16 Pro
iPhone 16
iPhone 15 Pro Max
iPhone 15
iPhone 14
iPhone 13
iPhone SE 2022
Google Pixel 9 Pro
Google Pixel 9
Google Pixel 8 Pro
Google Pixel 8a
Google Pixel 7a
OnePlus 12
OnePlus 12R
OnePlus Nord 4
Nothing Phone 2
Nothing Phone 2a
CMF Phone 1
Xiaomi 14
Xiaomi 14 Ultra
Redmi Note 13 Pro
Redmi Note 13
POCO X6 Pro
POCO F6
Realme GT 6
Realme 12 Pro
Vivo V30
Vivo X100 Pro
Oppo Reno12
Oppo Find X7 Ultra
Motorola Edge 50 Pro
Honor 200
Asus ROG Phone 8'''),
    'powerbanks': ('power_bank', '''Anker 737 Power Bank 24000mAh
Anker Prime Power Bank 27650mAh 250W
Anker Prime Power Bank 20000mAh 200W
Anker Prime Power Bank 12000mAh 130W
Anker 733 Power Bank
Anker 633 Magnetic Power Bank
Anker 622 Magnetic Power Bank
Anker 621 Magnetic Power Bank
Anker MagGo Power Bank 10000mAh 15W
Anker MagGo Power Bank 6600mAh
Anker Nano Power Bank 10000mAh 30W
Anker Nano Power Bank 5000mAh USB C
Anker PowerCore 10000 Power Bank
Anker PowerCore 20100 Power Bank
Anker PowerCore Essential 20000 Power Bank
Anker PowerCore Slim 10000 PD Power Bank
Anker PowerCore III Elite 25600 Power Bank
Goal Zero Venture 35 Power Bank
Goal Zero Venture 75 Power Bank
Goal Zero Sherpa 100AC Power Bank
UGREEN Nexode Power Bank 25000mAh 200W
UGREEN Nexode Power Bank 20000mAh 130W
UGREEN Nexode Power Bank 12000mAh 100W
UGREEN Power Bank 25000mAh 145W
UGREEN Magnetic Power Bank 10000mAh
UGREEN Nexode Power Bank 20000mAh 165W
Xiaomi Power Bank 3 20000mAh
Xiaomi Power Bank 3 Ultra Compact 10000mAh
Xiaomi 33W Power Bank 10000mAh Pocket Edition Pro
Xiaomi 22.5W Power Bank 10000mAh
Xiaomi 50W Power Bank 20000mAh
Redmi Power Bank 10000mAh
Redmi Power Bank 20000mAh
Baseus Blade Power Bank 100W 20000mAh
Baseus Blade HD Power Bank 100W
Baseus Adaman Power Bank 20000mAh 65W
Baseus Adaman Power Bank 20000mAh 22.5W
Baseus Bipow Power Bank 10000mAh
Baseus Bipow Power Bank 20000mAh
Baseus Magnetic Mini Power Bank 6000mAh
Belkin BoostCharge Power Bank 10000mAh
Belkin BoostCharge Power Bank 20000mAh
Belkin BoostCharge Magnetic Power Bank 5000mAh
Samsung EB-P3400 Power Bank 10000mAh
Samsung EB-P4520 Power Bank 20000mAh
Samsung EB-U3300 Wireless Power Bank
Nitecore NB10000 Power Bank
Nitecore NB20000 Power Bank
Sharge Shargeek 100 Power Bank
Zendure SuperTank Pro Power Bank'''),
    'earphones': ('headphones', '''Sony MDR EX15AP earphones
Sony MDR EX155AP earphones
Sony MDR EX255AP earphones
Sony MDR XB55AP earphones
Sony WI C100 earphones
Sony WI C200 earphones
Sony WI C310 earphones
Sony WI XB400 earphones
JBL C100SI earphones
JBL C150SI earphones
JBL C200SI earphones
JBL Endurance Run earphones
JBL Endurance Run 2 earphones
JBL Tune 110 earphones
JBL Tune 160 earphones
JBL Tune 205 earphones
JBL Tune 210 earphones
JBL Tune 290 earphones
JBL Tune 310C earphones
JBL Tune 125BT earphones
Sennheiser CX 80S earphones
Sennheiser CX 300S earphones
Sennheiser IE 100 Pro earphones
Sennheiser IE 200 earphones
Sennheiser IE 300 earphones
Sennheiser IE 600 earphones
Sennheiser IE 900 earphones
Shure SE215 earphones
Shure SE425 earphones
Shure SE535 earphones
Shure SE846 earphones
Audio Technica ATH E40 earphones
Audio Technica ATH E50 earphones
Audio Technica ATH E70 earphones
Final Audio E1000 earphones
Final Audio E2000 earphones
Final Audio E3000 earphones
Final Audio E4000 earphones
Final Audio E5000 earphones
FiiO FD1 earphones
FiiO FD3 earphones
FiiO FD5 earphones
FiiO FD7 earphones
FiiO FH3 earphones
FiiO FH5s earphones
FiiO FH7s earphones
FiiO FH9 earphones
FiiO JH3 earphones
FiiO JD3 earphones
FiiO FA7S earphones'''),
    'earbuds_wired_wireless': ('headphones', '''Apple EarPods USB C wired earbuds
Apple EarPods Lightning wired earbuds
Apple EarPods 3.5mm wired earbuds
FiiO FF1 wired earbuds
FiiO FF3 wired earbuds
FiiO FF3S wired earbuds
FiiO FF5 wired earbuds
FiiO EM5 wired earbuds
JBL Tune 305C wired earbuds
JBL T205 wired earbuds
VE Monk Plus wired earbuds
VE Monk Lite wired earbuds
Yincrow X6 wired earbuds
NiceHCK EB2S wired earbuds
NiceHCK EB2 wired earbuds
Moondrop Chaconne wired earbuds
Moondrop VX Classic wired earbuds
Moondrop U2 wired earbuds
Sennheiser MX 375 wired earbuds
Sennheiser MX 365 wired earbuds
Sony MDR E9LP wired earbuds
Panasonic RP HV094 wired earbuds
Philips SHE1350 wired earbuds
Edifier H180 wired earbuds
Edifier H185 wired earbuds
Apple AirPods Pro 2 wireless earbuds
Apple AirPods 4 wireless earbuds
Apple AirPods 3 wireless earbuds
Samsung Galaxy Buds3 Pro wireless earbuds
Samsung Galaxy Buds3 wireless earbuds
Samsung Galaxy Buds2 Pro wireless earbuds
Samsung Galaxy Buds FE wireless earbuds
Sony WF 1000XM5 wireless earbuds
Sony WF C700N wireless earbuds
Sony WF C500 wireless earbuds
Google Pixel Buds Pro 2 wireless earbuds
Google Pixel Buds A Series wireless earbuds
Nothing Ear 2024 wireless earbuds
Nothing Ear a wireless earbuds
OnePlus Buds Pro 3 wireless earbuds
OnePlus Buds 3 wireless earbuds
JBL Tune Buds wireless earbuds
JBL Live Pro 2 wireless earbuds
JBL Wave Beam wireless earbuds
Soundcore Liberty 4 NC wireless earbuds
Soundcore P20i wireless earbuds
Soundcore A20i wireless earbuds
Redmi Buds 5 Pro wireless earbuds
Realme Buds Air 5 Pro wireless earbuds
Bose QuietComfort Ultra wireless earbuds'''),
    'tablets': ('tablet', '''iPad A16
Apple iPad 10th generation tablet
Apple iPad 9th generation tablet
Apple iPad 8th generation tablet
Apple iPad 7th generation tablet
Apple iPad Air M2 11 inch tablet
Apple iPad Air M2 13 inch tablet
Apple iPad Air 5 tablet
Apple iPad Air 4 tablet
Apple iPad mini 6 tablet
Apple iPad mini A17 Pro tablet
Apple iPad Pro M4 11 inch tablet
Apple iPad Pro M4 13 inch tablet
Apple iPad Pro M2 11 inch tablet
Apple iPad Pro M2 12.9 inch tablet
Samsung Galaxy Tab S10 Ultra
Samsung Galaxy Tab S10 Plus
Samsung Galaxy Tab S9 Ultra
Samsung Galaxy Tab S9 Plus
Samsung Galaxy Tab S9
Samsung Galaxy Tab S9 FE
Samsung Galaxy Tab S8 Ultra
Samsung Galaxy Tab S8 Plus
Samsung Galaxy Tab S8
Samsung Galaxy Tab A9
Samsung Galaxy Tab A9 Plus
Samsung Galaxy Tab A8
Samsung Galaxy Tab A7 Lite
Samsung Galaxy Tab S6 Lite
Xiaomi Pad 6 tablet
Xiaomi Pad 6S Pro tablet
Xiaomi Pad 5 tablet
Redmi Pad SE tablet
Redmi Pad Pro tablet
Redmi Pad tablet
OnePlus Pad tablet
OnePlus Pad 2 tablet
OnePlus Pad Go tablet
Lenovo Tab P12 tablet
Lenovo Tab P11 Pro Gen 2 tablet
Lenovo Tab M11 tablet
Lenovo Tab M10 Plus Gen 3 tablet
Lenovo Tab M9 tablet
Lenovo Legion Tab Y700 tablet
Honor Pad 9 tablet
Honor Pad X9 tablet
Huawei MatePad 11.5 tablet
Huawei MatePad SE tablet
Amazon Fire HD 10 tablet
Nokia T20 tablet'''),
    'laptops': ('laptop', '''Lenovo LOQ 15IRX9 i5-13450HX 16GB RAM 512GB SSD RTX 4050
ASUS TUF A15 RTX 3060 16GB RAM 1TB SSD
ASUS TUF F15 laptop
ASUS TUF A16 laptop
ASUS ROG Strix G16 laptop
ASUS ROG Strix G18 laptop
ASUS ROG Zephyrus G14 laptop
ASUS ROG Zephyrus G16 laptop
ASUS Vivobook 15 laptop
ASUS Vivobook S15 laptop
ASUS Zenbook 14 OLED laptop
ASUS Zenbook Duo laptop
Lenovo LOQ 15APH8 laptop
Lenovo LOQ 15IAX9 laptop
Lenovo Legion 5 laptop
Lenovo Legion Pro 5i laptop
Lenovo Legion Slim 5 laptop
Lenovo Legion 7i laptop
Lenovo IdeaPad Slim 3 laptop
Lenovo IdeaPad Slim 5 laptop
Lenovo IdeaPad Gaming 3 laptop
Lenovo ThinkPad E14 laptop
Lenovo ThinkPad T14 laptop
Lenovo Yoga 7i laptop
HP Victus 15 laptop
HP Victus 16 laptop
HP Omen 16 laptop
HP Pavilion 15 laptop
HP Envy x360 laptop
HP Spectre x360 laptop
HP ProBook 450 G10 laptop
Dell Inspiron 15 3530 laptop
Dell Inspiron 14 5430 laptop
Dell XPS 13 9340 laptop
Dell XPS 15 9530 laptop
Dell G15 5530 laptop
Dell Latitude 5440 laptop
Acer Nitro V15 laptop
Acer Nitro 5 laptop
Acer Predator Helios Neo 16 laptop
Acer Aspire 5 laptop
Acer Swift Go 14 laptop
MSI Thin GF63 laptop
MSI Katana 15 laptop
MSI Cyborg 15 laptop
MSI Modern 14 laptop
Apple MacBook Air M2 laptop
Apple MacBook Air M3 laptop
Apple MacBook Pro M3 Pro laptop
Microsoft Surface Laptop 7'''),
    'fans': ('fan', '''Xiaomi Mi Smart Standing Fan 1C
Xiaomi Mi Smart Standing Fan 2
Xiaomi Mi Smart Standing Fan 2 Lite
Xiaomi Smart Standing Fan 2 Pro
Xiaomi Smart Standing Air Circulation Fan
Xiaomi Smart Desktop Air Circulation Fan
Vornado 133 fan
Vornado 133DC fan
Vornado 143 tower fan
Vornado 154 tower fan
Vornado 160 fan
Vornado 173 tower fan
Vornado 184 tower fan
Vornado 270 fan
Vornado 279T fan
Vornado 293 fan
Vornado 460 fan
Vornado 530 fan
Vornado 533 fan
Vornado 560 fan
Vornado 573 fan
Vornado 630 fan
Vornado 633 fan
Vornado 660 fan
Vornado 660 AE fan
Vornado 683 pedestal fan
Vornado 733 fan
Vornado 783 pedestal fan
Honeywell HT-900 fan
Honeywell HT-904 fan
Honeywell HYF290B tower fan
Honeywell HYF260 tower fan
Honeywell HTF210B fan
Honeywell HTF090B fan
Honeywell HF910 fan
Honeywell HT-908 fan
Honeywell HYF500 fan
Honeywell HT-900E fan
Dyson AM06 desk fan
Dyson AM07 tower fan
Dyson AM08 pedestal fan
Dyson AM09 hot cool fan
Dyson TP07 purifier fan
Dreo Nomad One tower fan
Dreo Pilot Max tower fan
Dreo PolyFan 513S fan
Dreo PolyFan 704S fan
Dreo PolyFan 502 fan
Lasko Wind Machine 3300 fan
Lasko B20200 box fan'''),
    'other_accessories': ('accessory', '''Samsung Galaxy A56 screen protector
iPad A16 cover
Logitech Combo Touch iPad
Samsung Galaxy S25 Ultra screen guard
Samsung Galaxy S25 Ultra cover
Samsung Galaxy S25 screen protector
Samsung Galaxy S24 Ultra case
iPhone 16 Pro Max case
iPhone 15 screen protector
Samsung Galaxy Tab S9 cover
Spigen Liquid Air Galaxy S25 Ultra case
Spigen Ultra Hybrid iPhone 16 case
ESR iPad Air M2 case
Apple Magic Keyboard iPad Pro
Apple Pencil Pro stylus
Apple Pencil 2 stylus
Logitech Crayon stylus
Samsung S Pen stylus
Logitech MX Master 3S mouse
Logitech MX Anywhere 3 mouse
Logitech G502 Hero mouse
Logitech G305 mouse
Logitech M185 mouse
Logitech M170 mouse
Razer DeathAdder V3 mouse
Razer Basilisk V3 mouse
SteelSeries Rival 3 mouse
Logitech MX Keys keyboard
Logitech K380 keyboard
Logitech K120 keyboard
Keychron K2 keyboard
Keychron K6 keyboard
Redragon K552 keyboard
Razer BlackWidow V4 keyboard
Logitech C920 webcam
Logitech C270 webcam
Logitech Brio 500 webcam
Razer Kiyo webcam
Anker 735 charger
Anker Nano 20W charger
Samsung 25W charger
Samsung 45W charger
Apple 20W USB C charger
UGREEN Nexode 65W charger
Baseus GaN5 65W charger
Anker PowerLine III USB cable
UGREEN USB C charging cable
Apple USB C charging cable
Belkin BoostCharge USB cable
Baseus Cafule USB cable'''),
}

cases=[]
for group,(category,raw) in GROUPS.items():
    queries=raw.splitlines()
    assert len(queries)==50,(group,len(queries))
    for i,query in enumerate(queries,1):
        case={'id':f'{group}-{i:02}', 'group':group,'query':query,'expected_category':category}
        if group=='earbuds_wired_wireless':
            case['expected_connection']='wired' if i<=25 else 'wireless'
        cases.append(case)
assert len({c['query'].casefold() for c in cases})==400
corpus={'description':'400 distinct product search inputs. Earbuds are split 25 wired / 25 wireless. Model names include historical and international products; no current Nepal stock, prices or retailer coverage are assumed. Queries are not imported into the catalog.',
'source_notes':'Manufacturer catalogues used to cross-check representative names; not every model has an individually verified retailer listing.',
'reference_catalogues':['https://help.goalzero.com/hc/en-us/sections/38334417074075-Power-Bank-User-Guides','https://www.anker.com/uk/collections/power-banks','https://us.ugreen.com/collections/power-bank','https://www.fiio.com/earphones','https://vornado.com/collections/circulators-fans-manuals','https://www.honeywellairs.com/product-category/fans/','https://www.mi.com/global/product/xiaomi-smart-desktop-air-circulation-fan/'],
'cases':cases}
Path(__file__).with_name('cases.json').write_text(json.dumps(corpus,indent=2)+'\n')
print({g:50 for g in GROUPS})

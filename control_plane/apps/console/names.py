"""Names of servers, platforms and places as people say them."""
from .collector import SOURCES

SERVERS = {source: value['label'].split(' · ')[0] for source, value in SOURCES.items()}
# Decision of the owner, 24 December 2026: AWG and TCP in Russia stay stopped, the networks there block them.
RESTING = {'gateway-ru': ('family-connect-friends-awg.service', 'family-connect-friends-tcp.service')}
STOPPED = ('failed', 'inactive', 'not_found')


def resting(source, services):
    """Services that are stopped on purpose. Once any of them runs, the server is judged like the others."""
    units = RESTING.get(source, ())
    return units if all(services.get(unit) in STOPPED for unit in units) else ()


PLATFORMS = {'android': 'Android', 'windows': 'Windows', 'linux': 'Linux', 'ios': 'iPhone', 'macos': 'Mac'}
# DB-IP Lite names cities in English only; an unknown name is shown as it is.
CITIES = {'Moscow': 'Москва', 'Saint Petersburg': 'Санкт-Петербург', 'St Petersburg': 'Санкт-Петербург', 'Kazan': 'Казань',
    'Kazan’': 'Казань', 'Yekaterinburg': 'Екатеринбург', 'Novosibirsk': 'Новосибирск', 'Nizhny Novgorod': 'Нижний Новгород',
    'Sochi': 'Сочи', 'Samara': 'Самара', 'Omsk': 'Омск', 'Chelyabinsk': 'Челябинск', 'Rostov-on-Don': 'Ростов-на-Дону', 'Ufa': 'Уфа',
    'Krasnoyarsk': 'Красноярск', 'Krasnodar': 'Краснодар', 'Perm': 'Пермь', 'Voronezh': 'Воронеж', 'Volgograd': 'Волгоград',
    'Saratov': 'Саратов', 'Tyumen': 'Тюмень', 'Tolyatti': 'Тольятти', 'Izhevsk': 'Ижевск', 'Barnaul': 'Барнаул', 'Irkutsk': 'Иркутск',
    'Khabarovsk': 'Хабаровск', 'Vladivostok': 'Владивосток', 'Yaroslavl': 'Ярославль', 'Makhachkala': 'Махачкала', 'Tomsk': 'Томск',
    'Orenburg': 'Оренбург', 'Kemerovo': 'Кемерово', 'Ryazan': 'Рязань', 'Tula': 'Тула', 'Kaliningrad': 'Калининград',
    'Stavropol': 'Ставрополь', 'Vladikavkaz': 'Владикавказ', 'Nalchik': 'Нальчик', 'Grozny': 'Грозный', 'Pyatigorsk': 'Пятигорск',
    'Amsterdam': 'Амстердам', 'Paris': 'Париж', 'Minsk': 'Минск', 'Tbilisi': 'Тбилиси', 'Yerevan': 'Ереван', 'Istanbul': 'Стамбул',
    'Berlin': 'Берлин', 'Warsaw': 'Варшава', 'London': 'Лондон', 'Astana': 'Астана', 'Almaty': 'Алматы', 'Beslan': 'Беслан',
    'Mozdok': 'Моздок', 'Alagir': 'Алагир', 'Ardon': 'Ардон', 'Digora': 'Дигора', 'Magas': 'Магас', 'Nazran': 'Назрань',
    'Cherkessk': 'Черкесск', 'Kislovodsk': 'Кисловодск', 'Yessentuki': 'Ессентуки', 'Mineralnye Vody': 'Минеральные Воды',
    'Derbent': 'Дербент', 'Maykop': 'Майкоп', 'Novorossiysk': 'Новороссийск', 'Anapa': 'Анапа', 'Gelendzhik': 'Геленджик',
    'Taganrog': 'Таганрог', 'Astrakhan': 'Астрахань', 'Penza': 'Пенза', 'Lipetsk': 'Липецк', 'Tambov': 'Тамбов', 'Kursk': 'Курск',
    'Belgorod': 'Белгород', 'Bryansk': 'Брянск', 'Oryol': 'Орёл', 'Kaluga': 'Калуга', 'Smolensk': 'Смоленск', 'Tver': 'Тверь',
    'Vladimir': 'Владимир', 'Ivanovo': 'Иваново', 'Kostroma': 'Кострома', 'Vologda': 'Вологда', 'Cherepovets': 'Череповец',
    'Arkhangelsk': 'Архангельск', 'Murmansk': 'Мурманск', 'Petrozavodsk': 'Петрозаводск', 'Pskov': 'Псков',
    'Veliky Novgorod': 'Великий Новгород', 'Syktyvkar': 'Сыктывкар', 'Kirov': 'Киров', 'Cheboksary': 'Чебоксары',
    'Ulyanovsk': 'Ульяновск', 'Saransk': 'Саранск', 'Yoshkar-Ola': 'Йошкар-Ола', 'Naberezhnye Chelny': 'Набережные Челны',
    'Magnitogorsk': 'Магнитогорск', 'Kurgan': 'Курган', 'Surgut': 'Сургут', 'Nizhnevartovsk': 'Нижневартовск',
    'Novokuznetsk': 'Новокузнецк', 'Abakan': 'Абакан', 'Bratsk': 'Братск', 'Ulan-Ude': 'Улан-Удэ', 'Chita': 'Чита',
    'Yakutsk': 'Якутск', 'Blagoveshchensk': 'Благовещенск', 'Simferopol': 'Симферополь', 'Sevastopol': 'Севастополь',
    'Khimki': 'Химки', 'Balashikha': 'Балашиха', 'Podolsk': 'Подольск', 'Mytishchi': 'Мытищи', 'Korolyov': 'Королёв',
    'Lyubertsy': 'Люберцы', 'Krasnogorsk': 'Красногорск', 'Odintsovo': 'Одинцово', 'Dubai': 'Дубай', 'Vienna': 'Вена',
    'Prague': 'Прага', 'Rome': 'Рим', 'Madrid': 'Мадрид', 'Frankfurt am Main': 'Франкфурт-на-Майне', 'Belgrade': 'Белград'}
COUNTRIES = {'RU': 'Россия', 'NL': 'Нидерланды', 'DE': 'Германия', 'FR': 'Франция', 'GE': 'Грузия', 'AM': 'Армения', 'TR': 'Турция',
    'BY': 'Беларусь', 'KZ': 'Казахстан', 'UZ': 'Узбекистан', 'KG': 'Киргизия', 'AZ': 'Азербайджан', 'UA': 'Украина', 'PL': 'Польша',
    'FI': 'Финляндия', 'EE': 'Эстония', 'LV': 'Латвия', 'LT': 'Литва', 'GB': 'Великобритания', 'US': 'США', 'IT': 'Италия',
    'ES': 'Испания', 'AT': 'Австрия', 'CZ': 'Чехия', 'RS': 'Сербия', 'AE': 'ОАЭ', 'IL': 'Израиль', 'TH': 'Таиланд', 'CN': 'Китай'}


def city(name):
    return CITIES.get(name, name)


def country(code):
    return COUNTRIES.get(code, code)

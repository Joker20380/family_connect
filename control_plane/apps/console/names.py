"""Names of platforms and cities as people say them."""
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
    'Berlin': 'Берлин', 'Warsaw': 'Варшава', 'London': 'Лондон', 'Astana': 'Астана', 'Almaty': 'Алматы'}


def city(name):
    return CITIES.get(name, name)

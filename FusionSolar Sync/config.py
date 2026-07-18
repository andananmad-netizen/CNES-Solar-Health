

HOST = "https://sg5.fusionsolar.huawei.com"

USERNAME = "am-api"
PASSWORD = "admin1234"


PLANTS = [
    {
        "name": "IDM-NPT",
        "stationCode": "NE=51519392",
        "capacity": 4553,
        "mainInverterId": 1000000051519401,
        "mainInverterType": 1
    },

    {
        "name": "AIT",
        "stationCode": "NE=52255345",
        "capacity": 972
    },

    {
        "name": "MITUTOYO",
        "stationCode": "NE=51202759",
        "capacity": 88
    }
]

print("CONFIG USER :", USERNAME)
print("PASSWORD LENGTH :", len(PASSWORD))
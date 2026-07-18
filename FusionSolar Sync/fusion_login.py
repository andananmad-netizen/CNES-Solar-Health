import requests
from config import HOST, USERNAME, PASSWORD


def create_session():

    session = requests.Session()

    url = HOST + "/thirdData/login"


    data = {
        "userName": USERNAME,
        "systemCode": PASSWORD
    }


    headers = {
        "Content-Type":
        "application/json;charset=UTF-8"
    }


    print("================")
    print("LOGIN URL")
    print(url)

    print("USERNAME")
    print(USERNAME)

    print("PASSWORD LENGTH")
    print(len(PASSWORD))

    print("JSON")
    print(data)
    print("================")


    response = session.post(
        url,
        json=data,
        headers=headers
    )


    print("LOGIN RESULT")
    print(response.text)


    if response.json().get("success"):

        print("LOGIN SUCCESS")

        return session

    else:

        print("LOGIN FAIL")

        return None
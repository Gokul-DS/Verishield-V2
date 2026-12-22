"""Read a real single-case preview before posting a deletion in a synthetic test."""
import re


def preview_data(client, case):
    response = client.get(f"/history/delete/{case}")
    assert response.status_code == 200
    token = re.search(r'name="preview" value="([^"]+)"', response.text)[1]
    return {"preview": token, "confirm": f"{case:06d}"}


def remove_case(client, case):
    return client.post(f"/history/delete/{case}", data=preview_data(client, case))

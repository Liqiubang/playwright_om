from playwright.sync_api import expect


def test_send_sms(page, shot):
    """国际短信营销模板发送：选择 +86 区号、填写号码、选模板、提交并验证 DELIVRD 送达"""
    page.goto(
        'http://omdev.cm253.com/control/sms/cl_international_sms_market/overviews',
        wait_until="domcontentloaded",
        timeout=60000,
    )
    shot("01_打开短信发送页面")

    page.locator("#areaCode").click()
    page.locator("#areaCode").fill("86")
    page.get_by_text("+86 China").click()
    shot("02_选择国家区号_+86")

    page.get_by_role("textbox", name="电话号码").click()
    page.get_by_role("textbox", name="电话号码").fill("15673494722")
    shot("03_填写电话号码")

    page.get_by_text("营销模板").click()
    page.get_by_role("row", name="Marketing promotion [{s}]").locator("a").click()
    shot("04_选择营销模板")

    page.locator("#body_0_body").click()
    page.locator("#body_0_body").fill("1")
    page.locator("#body_1_body").click()
    page.locator("#body_1_body").fill("1")
    shot("05_填写模板参数")

    page.get_by_role("button", name="提 交").click()
    shot("06_点击提交")

    page.get_by_role("button", name="发送消息").click()
    shot("07_点击发送消息")

    expect(page.locator("#child-root")).to_contain_text("\"DELIVRD\"", timeout=60000)
    shot("08_短信送达_DELIVRD")

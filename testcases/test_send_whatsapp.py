from playwright.sync_api import expect


def test_send_whatsapp(page, shot):
    """WhatsApp 模板消息发送：选择 API Key、填写收件人、选发送者和模板、提交并发送验证"""
    page.goto('http://omdev.cm253.com/control/whatsapp/home', timeout=60000)
    page.get_by_role("button", name="check-circle 3 发送 WhatsApp 消息").click()
    shot("01_打开发送WhatsApp消息面板")

    page.locator("#appKey").click()
    page.get_by_text("testyxseBWUBvmxw6OxSksU").click()
    shot("02_选择API_Key")

    page.locator("#phoneArea").click()
    page.locator("#phoneArea").fill("86")
    page.get_by_text("🇨🇳 86 China").click()
    shot("03_选择国家区号_86")

    page.locator("#phoneNumber").click()
    page.locator("#phoneNumber").fill("15673494722")
    shot("04_填写收件人号码")

    page.get_by_role("combobox", name="* 发送者").click()
    page.get_by_text("Authentication TIG +62 852-1541-").click()
    shot("05_选择发送者")

    page.get_by_role("combobox", name="* WhatsApp 模板").click()
    page.wait_for_timeout(2000)
    page.locator("a.om-whatsapp-typography").first.click()
    shot("06_选择WhatsApp模板")

    page.locator("#body_0_body").click()
    page.locator("#body_0_body").fill("1")
    page.locator("#button_0_body").click()
    page.locator("#button_0_body").fill("1")
    shot("07_填写模板参数")

    page.get_by_role("button", name="提 交").click()
    shot("08_点击提交")

    page.get_by_role("button", name="发送消息").click()

    # 断言弹框提示内容（顶部 toast）
    toast = page.get_by_text("Submitted success")
    expect(toast).to_be_visible(timeout=15000)
    shot("09_发送成功提示")

    popup_text = toast.inner_text()
    print(f"[POPUP] {popup_text}")
    assert "success" in popup_text.lower(), f"弹框内容未包含成功提示: {popup_text}"

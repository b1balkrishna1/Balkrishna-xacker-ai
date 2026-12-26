"""
BALKRISHNA XACKER AI - Standalone Android App
==============================================
Ye ek real Kivy app hai - Termux ki zaroorat nahi, apna khud ka icon,
apna khud ka UI. GitHub Actions se build hoga (dekho README.md).
"""

import os
import threading
import requests

from kivy.app import App
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.scrollview import ScrollView
from kivy.uix.label import Label
from kivy.uix.textinput import TextInput
from kivy.uix.button import Button
from kivy.uix.gridlayout import GridLayout
from kivy.clock import Clock
from kivy.core.window import Window

APP_NAME = "Balkrishna Xacker AI"

# ---- API Keys: yahan apni daalo ----
GEMINI_API_KEY = "YAHAN_APNI_GEMINI_KEY_DAALO"
OPENWEATHER_API_KEY = "YAHAN_WEATHER_KEY_DAALO"
DEFAULT_CITY = "Delhi"

chat_history = []

# Android-only imports (phone pe compile hone par hi kaam karenge)
try:
    from jnius import autoclass, cast
    from android import mActivity
    ANDROID = True
except Exception:
    ANDROID = False


def ask_gemini(question):
    url = (
        "https://generativelanguage.googleapis.com/v1beta/models/"
        f"gemini-2.0-flash:generateContent?key={GEMINI_API_KEY}"
    )
    contents = []
    for turn in chat_history:
        contents.append({"role": turn["role"], "parts": [{"text": turn["text"]}]})
    contents.append({"role": "user", "parts": [{"text": question}]})

    system_instruction = {
        "parts": [{
            "text": (
                f"Tum '{APP_NAME}' ho, ek smart personal AI assistant. Hindi/Hinglish "
                "mein, seedha aur practical jawab do. Lambi bhoomika mat do."
            )
        }]
    }
    payload = {"contents": contents, "systemInstruction": system_instruction}
    try:
        r = requests.post(url, json=payload, timeout=30)
        data = r.json()
        return data["candidates"][0]["content"]["parts"][0]["text"]
    except Exception as e:
        return f"AI se jawab nahi mila: {e}"


def get_live_weather(city=None):
    city = city or DEFAULT_CITY
    url = (
        f"https://api.openweathermap.org/data/2.5/weather?q={city}"
        f"&appid={OPENWEATHER_API_KEY}&units=metric&lang=hi"
    )
    try:
        r = requests.get(url, timeout=10)
        data = r.json()
        if r.status_code != 200:
            return f"Weather nahi mila: {data.get('message', 'unknown error')}"
        temp = data["main"]["temp"]
        desc = data["weather"][0]["description"]
        return f"{city} mein abhi {temp}°C hai ({desc})."
    except Exception as e:
        return f"Weather fetch nahi ho paya: {e}"


def get_time():
    import datetime
    now = datetime.datetime.now()
    return now.strftime("Abhi time hai %I:%M %p, date %d-%m-%Y")


def open_dialer(number=""):
    """Dialer kholta hai (number ke saath) - tap karke confirm user karega, koi dangerous permission nahi chahiye."""
    if not ANDROID:
        return "Ye feature sirf phone pe compiled app mein kaam karega."
    try:
        Intent = autoclass("android.content.Intent")
        Uri = autoclass("android.net.Uri")
        intent = Intent(Intent.ACTION_DIAL)
        intent.setData(Uri.parse(f"tel:{number}"))
        mActivity.startActivity(intent)
        return f"Dialer khol diya, {number} ke saath. Call button khud dabao."
    except Exception as e:
        return f"Dialer nahi khul paya: {e}"


def open_sms(number="", message=""):
    """Messaging app kholta hai message pre-filled - koi dangerous permission nahi chahiye."""
    if not ANDROID:
        return "Ye feature sirf phone pe compiled app mein kaam karega."
    try:
        Intent = autoclass("android.content.Intent")
        Uri = autoclass("android.net.Uri")
        intent = Intent(Intent.ACTION_SENDTO)
        intent.setData(Uri.parse(f"smsto:{number}"))
        intent.putExtra("sms_body", message)
        mActivity.startActivity(intent)
        return "Messaging app khol diya, message type ho chuka hai - send khud dabao."
    except Exception as e:
        return f"SMS app nahi khul paya: {e}"


def open_other_app(package_name):
    if not ANDROID:
        return "Ye feature sirf phone pe compiled app mein kaam karega."
    try:
        context = mActivity.getApplicationContext()
        pm = context.getPackageManager()
        intent = pm.getLaunchIntentForPackage(package_name)
        if intent is None:
            return f"{package_name} install nahi hai ya launch nahi ho saka."
        mActivity.startActivity(intent)
        return f"{package_name} khol diya."
    except Exception as e:
        return f"App nahi khul paya: {e}"


class ChatBubble(Label):
    def __init__(self, text, **kwargs):
        super().__init__(
            text=text,
            size_hint_y=None,
            halign="left",
            valign="top",
            padding=(10, 10),
            **kwargs,
        )
        self.bind(width=lambda *a: self.setter("text_size")(self, (self.width, None)))
        self.bind(texture_size=lambda *a: setattr(self, "height", self.texture_size[1] + 20))


class BalkrishnaUI(BoxLayout):
    def __init__(self, **kwargs):
        super().__init__(orientation="vertical", **kwargs)
        Window.clearcolor = (0.04, 0.04, 0.06, 1)

        title = Label(
            text=f"[b]{APP_NAME}[/b]", markup=True, size_hint_y=None, height=50,
            font_size=22, color=(0, 1, 0.4, 1),
        )
        self.add_widget(title)

        self.scroll = ScrollView(size_hint=(1, 1))
        self.chat_box = BoxLayout(orientation="vertical", size_hint_y=None, spacing=8, padding=8)
        self.chat_box.bind(minimum_height=self.chat_box.setter("height"))
        self.scroll.add_widget(self.chat_box)
        self.add_widget(self.scroll)

        quick_row = GridLayout(cols=4, size_hint_y=None, height=45, spacing=4)
        for label, fn in [
            ("Time", self.do_time),
            ("Weather", self.do_weather),
            ("Call", self.do_call),
            ("SMS", self.do_sms),
        ]:
            btn = Button(text=label, background_color=(0.1, 0.4, 0.2, 1))
            btn.bind(on_release=lambda inst, f=fn: f())
            quick_row.add_widget(btn)
        self.add_widget(quick_row)

        input_row = BoxLayout(size_hint_y=None, height=50, spacing=4)
        self.text_input = TextInput(multiline=False, hint_text="Kuch bhi poochho...")
        self.text_input.bind(on_text_validate=lambda *a: self.send_message())
        send_btn = Button(text="Send", size_hint_x=0.25, background_color=(0, 0.5, 0.3, 1))
        send_btn.bind(on_release=lambda *a: self.send_message())
        input_row.add_widget(self.text_input)
        input_row.add_widget(send_btn)
        self.add_widget(input_row)

        self.add_bubble(f"{APP_NAME}: Namaste! Kuch bhi poochho — time, weather, ya general sawal.", me=False)

    def add_bubble(self, text, me=True):
        color = (1, 1, 1, 1) if me else (0, 1, 0.4, 1)
        bubble = ChatBubble(text=text, color=color)
        self.chat_box.add_widget(bubble)
        Clock.schedule_once(lambda dt: setattr(self.scroll, "scroll_y", 0), 0.1)

    def send_message(self):
        msg = self.text_input.text.strip()
        if not msg:
            return
        self.text_input.text = ""
        self.add_bubble(f"Tum: {msg}")
        threading.Thread(target=self._ai_reply, args=(msg,), daemon=True).start()

    def _ai_reply(self, msg):
        answer = ask_gemini(msg)
        chat_history.append({"role": "user", "text": msg})
        chat_history.append({"role": "model", "text": answer})
        if len(chat_history) > 20:
            del chat_history[:2]
        Clock.schedule_once(lambda dt: self.add_bubble(f"{APP_NAME}: {answer}", me=False))

    def do_time(self):
        self.add_bubble(f"{APP_NAME}: {get_time()}", me=False)

    def do_weather(self):
        self.add_bubble(f"{APP_NAME}: {get_live_weather()}", me=False)

    def do_call(self):
        result = open_dialer(self.text_input.text.strip() or "")
        self.add_bubble(f"{APP_NAME}: {result}", me=False)

    def do_sms(self):
        result = open_sms(self.text_input.text.strip() or "", "")
        self.add_bubble(f"{APP_NAME}: {result}", me=False)


class BalkrishnaApp(App):
    def build(self):
        self.title = APP_NAME
        return BalkrishnaUI()


if __name__ == "__main__":
    BalkrishnaApp().run()

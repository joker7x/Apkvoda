import requests
import threading
from kivy.app import App
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label
from kivy.uix.textinput import TextInput
from kivy.uix.button import Button
from kivy.uix.spinner import Spinner
from kivy.uix.scrollview import ScrollView
from kivy.clock import Clock
from kivy.utils import get_color_from_hex

# --- Data from original kroot.py ---
fakka_products = [
    "Fakka_2.5_Unite", "Fakka_4.25_Unite", "Fakka_5_Unite", "Fakka_6_NewUnite",
    "Fakka_7_Unite", "Fakka_9_Unite", "Fakka_10_Unite", "Fakka_10_NewUnite",
    "Fakka_10.5_Unite", "Fakka_11.5_Unite", "Fakka_12_Unite", "Fakka_12.5_Unite",
    "Fakka_13_Unite", "Fakka_13.5_Unite", "Fakka_15_Unite", "Fakka_15_NewUnite",
    "Fakka_15.5_Unite", "Fakka_16.5_Unite", "Fakka_17.5_Unite", "Fakka_19.5_NewUnite",
    "Fakka_20_Unite", "Fakka_26_Unite"
]

mared_products = [
    "Mared_10_Minuts", "Mared_10_Flexs", "Mared_10_Social"
]

all_products = fakka_products + mared_products

class KrootApp(App):
    def build(self):
        self.title = "Vodafone Cash - Fakka & Mared"
        
        # Main Layout
        layout = BoxLayout(orientation='vertical', padding=20, spacing=15)
        
        # Header
        layout.add_widget(Label(
            text="Vodafone Cash Purchase",
            font_size='24sp',
            bold=True,
            size_hint_y=None,
            height=50,
            color=get_color_from_hex("#E60000") # Vodafone Red
        ))

        # Product Selection
        layout.add_widget(Label(text="Select Product:", size_hint_y=None, height=30, halign='left'))
        self.product_spinner = Spinner(
            text="Choose a card...",
            values=all_products,
            size_hint_y=None,
            height=50,
            background_color=get_color_from_hex("#333333")
        )
        layout.add_widget(self.product_spinner)

        # Receiver Number
        layout.add_widget(Label(text="Receiver Number:", size_hint_y=None, height=30))
        self.receiver_input = TextInput(
            placeholder="01xxxxxxxxx",
            multiline=False,
            input_filter='int',
            size_hint_y=None,
            height=50
        )
        layout.add_widget(self.receiver_input)

        # PIN
        layout.add_widget(Label(text="Vodafone Cash PIN (6 digits):", size_hint_y=None, height=30))
        self.pin_input = TextInput(
            placeholder="******",
            multiline=False,
            password=True,
            input_filter='int',
            size_hint_y=None,
            height=50
        )
        layout.add_widget(self.pin_input)

        # Purchase Button
        self.buy_button = Button(
            text="Execute Purchase",
            background_color=get_color_from_hex("#E60000"),
            bold=True,
            size_hint_y=None,
            height=60
        )
        self.buy_button.bind(on_press=self.start_purchase_thread)
        layout.add_widget(self.buy_button)

        # Logs / Output
        layout.add_widget(Label(text="Status Logs:", size_hint_y=None, height=30))
        self.log_scroll = ScrollView(size_hint=(1, 1))
        self.log_label = Label(
            text="Ready.\n",
            size_hint_y=None,
            halign='left',
            valign='top',
            text_size=(400, None), # Width will be updated later
            color=get_color_from_hex("#CCCCCC")
        )
        self.log_label.bind(texture_size=self._update_log_height)
        self.log_scroll.add_widget(self.log_label)
        layout.add_widget(self.log_scroll)

        return layout

    def _update_log_height(self, instance, size):
        instance.height = size[1]
        instance.text_size = (instance.width, None)

    def log(self, message):
        def _log(dt):
            self.log_label.text += f"> {message}\n"
            # Auto-scroll to bottom
            self.log_scroll.scroll_y = 0
        Clock.schedule_once(_log)

    def start_purchase_thread(self, instance):
        # Validation
        product = self.product_spinner.text
        receiver = self.receiver_input.text.strip()
        pin = self.pin_input.text.strip()

        if product == "Choose a card...":
            self.log("Error: Please select a product.")
            return
        if not (receiver.startswith('01') and len(receiver) == 11):
            self.log("Error: Invalid receiver number.")
            return
        if len(pin) != 6:
            self.log("Error: PIN must be 6 digits.")
            return

        self.buy_button.disabled = True
        self.log(f"Starting purchase: {product} for {receiver}...")
        
        # Run network calls in background
        thread = threading.Thread(target=self.run_logic, args=(product, receiver, pin))
        thread.start()

    def run_logic(self, product, receiver, pin):
        try:
            self.log("Authenticating...")
            seamless_token, msisdn_sender = self.get_seamless_and_msisdn()
            self.log(f"Sender MSISDN: {msisdn_sender}")
            
            access_token = self.get_access_token(seamless_token)
            self.log("Access Token acquired.")

            self.log("Executing order...")
            result = self.execute_order(product, receiver, pin, msisdn_sender, access_token)
            self.log(f"Result: {result}")

        except Exception as e:
            self.log(f"Critical Error: {str(e)}")
        finally:
            def re_enable(dt):
                self.buy_button.disabled = False
            Clock.schedule_once(re_enable)

    def get_seamless_and_msisdn(self):
        url = "http://mobile.vodafone.com.eg/checkSeamless/realms/vf-realm/protocol/openid-connect/auth"
        params = {'client_id': "cash-app"}
        headers = {
            'User-Agent': "okhttp/4.12.0", 'clientId': "AnaVodafoneAndroid",
            'x-agent-operatingsystem': "16", 'x-agent-device': "Samsung SM-A165F",
            'x-agent-version': "2025.11.1", 'x-agent-build': "1063",
            'device-id': "b26ba335813fad21"
        }
        resp = requests.get(url, params=params, headers=headers, timeout=15)
        if resp.status_code != 200:
            raise Exception(f"Seamless Auth Failed ({resp.status_code})")
        data = resp.json()
        raw_msisdn = data.get("msisdn")
        formatted_msisdn = ('0' + raw_msisdn) if (raw_msisdn and raw_msisdn.startswith('1')) else raw_msisdn
        return data.get("seamlessToken"), formatted_msisdn

    def get_access_token(self, seamless_token):
        url = "https://mobile.vodafone.com.eg/auth/realms/vf-realm/protocol/openid-connect/token"
        payload = {
            'grant_type': "password",
            'client_secret': "b86e30a8-ae29-467a-a71f-65c73f2ff5e3",
            'client_id': "cash-app"
        }
        headers = {
            'User-Agent': "okhttp/4.12.0", 'seamlessToken': seamless_token,
            'silentLogin': "true", 'clientId': "AnaVodafoneAndroid",
            'x-agent-operatingsystem': "16", 'x-agent-device': "Samsung SM-A165F",
            'x-agent-version': "2025.11.1", 'x-agent-build': "1063",
            'device-id': "b26ba335813fad21"
        }
        resp = requests.post(url, data=payload, headers=headers, timeout=15)
        if resp.status_code != 200:
            raise Exception(f"Token Acquisition Failed ({resp.status_code})")
        return resp.json().get("access_token")

    def execute_order(self, product, receiver, pin, sender, token):
        url = "https://mobile.vodafone.com.eg/services/dxl/pom/productOrder"
        payload = {
            "channel": {"name": "MobileApp"},
            "orderItem": [{
                "action": "insert",
                "id": product,
                "product": product,
                "@type": "CashFakkaAndMared",
                "eCode": 0,
                "characteristic": [
                    {"name": "PaymentMethod", "value": "VFCash"},
                    {"name": "USE_EMONEY", "value": "False"},
                    {"name": "MerchantCode", "value": ""}
                ],
                "relatedParty": [
                    {"id": sender, "name": "MSISDN", "role": "Subscriber"},
                    {"id": receiver, "name": "Receiver", "role": "Receiver"}
                ]
            }],
            "relatedParty": [{"id": pin, "name": "pin", "role": "Requestor"}],
            "@type": "CashFakkaAndMared"
        }
        headers = {
            'User-Agent': "okhttp/4.12.0", 'Authorization': f"Bearer {token}",
            'api-host': "ProductOrderingManagement", 'useCase': "CashFakkaAndMared",
            'X-Request-ID': "bb81cbe5-0c77-4673-945e-d2c0de90007a", 'device-id': "b26ba335813fad21",
            'msisdn': sender, 'clientId': "AnaVodafoneAndroid", 'Content-Type': "application/json"
        }
        resp = requests.post(url, json=payload, headers=headers, timeout=20)
        return resp.text

if __name__ == "__main__":
    KrootApp().run()

"""Small Telegram Bot API client using the Python standard library."""
import json
import urllib.error
import urllib.request


class TelegramError(Exception):
    def __init__(self, code, retry_after=0):
        super().__init__(f'Telegram API error {code}')
        self.code, self.retry_after = code, retry_after


class Telegram:
    def __init__(self, token):
        self.base = 'https://api.telegram.org/bot' + token + '/'

    def call(self, method, **payload):
        req = urllib.request.Request(self.base + method, data=json.dumps(payload).encode(),
                                     headers={'Content-Type': 'application/json'})
        try:
            with urllib.request.urlopen(req, timeout=40) as response:
                result = json.load(response)
        except urllib.error.HTTPError as error:
            try:
                body = json.load(error)
            except ValueError:
                body = {}
            raise TelegramError(error.code, body.get('parameters', {}).get('retry_after', 0)) from None
        except (OSError, ValueError):
            raise TelegramError(0) from None
        if not result.get('ok'):
            raise TelegramError(result.get('error_code', 0))
        return result['result']

    def send(self, chat_id, text):
        return self.call('sendMessage', chat_id=chat_id, text=text[:4000],
                         reply_markup={'keyboard': [[{'text': 'Афиша'}, {'text': 'Подать заявку'}],
                                                    [{'text': '/human'}, {'text': '/help'}]],
                                       'resize_keyboard': True})

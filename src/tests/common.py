from atl.devices.Notifire_NF3000.parser import Parser


def post_event(self):
    self.prepare_evententry()
    self.post_new_entry(self.evententry)


def post_new_entry(self, new_entry):
    pass


def post_app_msg(self, app_msg):
    print()
    print("APP:", app_msg)


Parser.post_event = post_event
Parser.post_new_entry = post_new_entry
Parser.post_app_msg = post_app_msg

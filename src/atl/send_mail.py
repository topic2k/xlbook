#!/usr/bin/env python
# http://code.activestate.com/recipes/511443-cross-platform-startfile-and-mailto-functions/

"""
Utilities for opening files or URLs in the registered default application
and for sending e-mail using the user's preferred composer.

"""

# 03.11.2019
#       - adopted for Python 3

__version__ = '2.0'
__all__ = ['open_cmd', 'send_mail', 'MAPIError']

import os
import shutil
import subprocess
import sys
import webbrowser
from email.utils import encode_rfc2231


_controllers = {}
_open = None


class MAPIError(SystemError):

    def __init__(self, code):
        super().__init__()
        self.code = code

    def __str__(self):
        return 'Mail error %d' % (self.code,)


class BaseController(object):
    """ Base class for open program controllers. """

    def __init__(self, name):
        self.name = name

    def open(self, filename):
        raise NotImplementedError


class Controller(BaseController):
    """ Controller for a generic open program. """

    def __init__(self, *args):
        super(Controller, self).__init__(os.path.basename(args[0]))
        self.args = list(args)

    @staticmethod
    def _invoke(cmdline):
        if sys.platform[:3] == 'win':
            closefds = False
            startupinfo = subprocess.STARTUPINFO()
            startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        else:
            closefds = True
            startupinfo = None

        if os.environ.get('DISPLAY') or sys.platform[:3] == 'win' or sys.platform == 'darwin':
            inout = open(os.devnull, 'r+')
        else:
            # for TTY programs, we need stdin/out
            inout = None

        # if possible, put the child precess in separate process group,
        # so keyboard interrupts don't affect child precess as well as
        # Python
        setsid = getattr(os, 'setsid', None)
        if not setsid:
            setsid = getattr(os, 'setpgrp', None)

        pipe = subprocess.Popen(
            cmdline,
            stdin=inout,
            stdout=inout,
            stderr=inout,
            close_fds=closefds,
            preexec_fn=setsid,
            startupinfo=startupinfo
        )

        # It is assumed that this kind of tools (gnome-open, kfmclient,
        # exo-open, xdg-open and open for OSX) immediately exit after lauching
        # the specific application
        returncode = pipe.wait()
        return not returncode

    def open(self, filename):
        if isinstance(filename, str):
            cmdline = self.args + [filename]
        else:
            # assume it is a sequence
            cmdline = self.args + filename
        try:
            return self._invoke(cmdline)
        except OSError:
            return False


# Platform support for Windows
if sys.platform[:3] == 'win':

    class Start(BaseController):
        """ Controller for the win32 start progam through os.startfile."""

        def open(self, filename):
            try:
                # noinspection PyUnresolvedReferences
                os.startfile(filename)
            except WindowsError:
                # [Error 22] No application is associated with the specified
                # file for this operation: '<URL>'
                return False
            else:
                return True

    _controllers['windows-default'] = Start('start')
    _open = _controllers['windows-default'].open


# Platform support for MacOS
elif sys.platform == 'darwin':
    _controllers['open'] = Controller('open')
    _open = _controllers['open'].open


# Platform support for Unix
else:
    class KfmClient(Controller):
        """ Controller for the KDE kfmclient program. """

        def __init__(self, kfmclient='kfmclient'):
            super(KfmClient, self).__init__(kfmclient, 'exec')


    def detect_desktop_environment():
        """
        Checks for known desktop environments

        Return the desktop environments name, lowercase (kde, gnome, xfce)
        or "generic"

        """

        desktop_environment = 'generic'

        if os.environ.get('KDE_FULL_SESSION') == 'true':
            desktop_environment = 'kde'
        elif os.environ.get('GNOME_DESKTOP_SESSION_ID'):
            desktop_environment = 'gnome'
        else:
            try:
                info = subprocess.getoutput('xprop -root _DT_SAVE_MODE')
                if ' = "xfce4"' in info:
                    desktop_environment = 'xfce'
            except (OSError, RuntimeError):
                pass

        return desktop_environment


    def register_x_controllers():
        if shutil.which('kfmclient'):
            _controllers['kde-open'] = KfmClient()

        for command in ('gnome-open', 'exo-open', 'xdg-open'):
            if shutil.which(command):
                _controllers[command] = Controller(command)

        return

    def get():
        controllers_map = {
            'gnome': 'gnome-open',
            'kde': 'kde-open',
            'xfce': 'exo-open',
        }

        desktop_environment = detect_desktop_environment()

        try:
            controller_name = controllers_map[desktop_environment]
            return _controllers[controller_name].open

        except KeyError:
            if 'xdg-open' in _controllers:
                return _controllers['xdg-open'].open
            else:
                return webbrowser.open


    if os.environ.get("DISPLAY"):
        register_x_controllers()
    _open = get()


def open_cmd(filename):
    """ Open a file or an URL in the registered default application. """

    return _open(filename)


def _fix_addresses(**kwargs):
    for headername in ('to', 'cc', 'bcc'):
        headervalue = None
        try:
            headervalue = kwargs[headername]
            if not headervalue:
                del kwargs[headername]
                continue
            elif not isinstance(headervalue, str):
                # assume it is a sequence
                headervalue = ','.join(headervalue)

        except KeyError:
            pass
        except TypeError:
            raise TypeError(
                f'string or sequence expected for '
                f'"{headername}", {type(headervalue).__name__} found'
            )
        else:
            translation_map = {'%': '%25', '&': '%26', '?': '%3F'}
            for char, replacement in translation_map.items():
                headervalue = headervalue.replace(char, replacement)
            kwargs[headername] = headervalue

    return kwargs


def mailto_format(**kwargs):
    # TODO: implement utf8 option

    kwargs = _fix_addresses(**kwargs)
    parts = []
    for headername in ('to', 'cc', 'bcc', 'subject', 'body', 'attach'):
        if headername in kwargs:
            headervalue = kwargs[headername]
            if not headervalue:
                continue
            if headername in ('to', 'cc', 'bcc'):
                parts.append(f'{headername}={headervalue}')
            else:
                headervalue = encode_rfc2231(headervalue)  # TODO: check
                parts.append(f'{headername}={headervalue}')

    mailto_string = f"send_mail:{kwargs.get('to', '')}"
    if parts:
        mailto_string = f"{mailto_string}?{'&'.join(parts)}"

    return mailto_string


def send_mail(to, cc='', bcc='', subject='', body='', attach=''):
    """
    Send an e-mail using the user's preferred composer.

    Open the user's preferred e-mail composer in order to send a mail to
    address(es) that must follow the syntax of RFC822. Multiple addresses
    may be provided (for address, cc and bcc parameters) as separate
    arguments.

    All parameters provided are used to prefill corresponding fields in
    the user's e-mail composer. The user will have the opportunity to
    change any of this information before actually sending the e-mail.

    to      - specify the destination to
    cc      - specify a to to be copied on the e-mail
    bcc     - specify a to to be blindly copied on the e-mail
    subject - specify a subject for the e-mail
    body    - specify a body for the e-mail. Since the user will be able
              to make changes before actually sending the e-mail, this
              can be used to provide the user with a template for the
              e-mail text may contain linebreaks
    attach  - specify an attachment for the e-mail. file must point to
              an existing file

    """
    if shutil.which('thunderbird'):
        attachments = []
        if isinstance(attach, str):
            attach_work = attach.split(';')
        elif isinstance(attach, (list, tuple)):
            attach_work = attach
        else:
            raise TypeError(f"Unsupported type '{type(attach)}' for argument 'attach'.")

        for filename in attach_work:
            if os.path.exists(filename):
                attachments.append(os.path.abspath(filename))
        attach = ','.join(attachments)
        mailto_string = r'"to=' + to + r',cc=' + cc + r',bcc=' + bcc
        mailto_string += r",subject='" + subject + r"',body='" + body
        mailto_string += r"',attachment='" + attach + r"'" + r'"'
        os.popen('xterm -e thunderbird -compose ' + mailto_string)
    else:
        mailto_string = mailto_format(**locals())
        return open_cmd(mailto_string)


if __name__ == '__main__':
    import sys

    send_mail(
        to="info@atlogger.de",
        subject="Test Message Subject",
        body="Hi,\r\n\r\nthis is a quick test message,\r\n\r\ncheers",
        attach=sys.argv[0]
    )

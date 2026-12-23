#!/usr/bin/env python
"""Acme Shop, the KemyPay example for Django. Run: python manage.py migrate && python manage.py runserver"""

import os
import sys

if __name__ == "__main__":
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "acme.settings")
    from django.core.management import execute_from_command_line

    execute_from_command_line(sys.argv)

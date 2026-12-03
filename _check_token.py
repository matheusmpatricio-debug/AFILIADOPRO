# -*- coding: utf-8 -*-
import os, sys
ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)
import config
config.load_env()
from skills import meta_expiry_check
meta_expiry_check.check_and_alert()

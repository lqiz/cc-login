from setuptools import setup

APP = ["cc-login.py"]
OPTIONS = {
    "argv_emulation": False,
    "plist": {
        "LSUIElement": True,
        "CFBundleName": "cc-login",
        "CFBundleDisplayName": "cc-login",
        "CFBundleIdentifier": "com.local.cc-login",
        "CFBundleVersion": "1.0.0",
        "NSHighResolutionCapable": True,
    },
    "packages": ["rumps"],
}

setup(
    app=APP,
    name="cc-login",
    options={"py2app": OPTIONS},
    setup_requires=["py2app"],
)

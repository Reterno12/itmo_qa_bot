from setuptools import find_packages, setup

setup(
    name="qa-project",
    version="0.1.0",
    packages=find_packages(),
    install_requires=[
        "requests",
        "beautifulsoup4",
        "python-telegram-bot>=20",
        "openai>=1.30.0",
        "python-dotenv>=1.0.0",
        "tiktoken>=0.6.0",
    ],
)

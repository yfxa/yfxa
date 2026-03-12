from setuptools import setup, find_packages

setup(
    name="sketch-to-cad",
    version="0.1.0",
    packages=find_packages(),
    install_requires=[
        "websockets>=12.0",
        "rhino3dm>=8.0.0",
        "numpy>=1.24.0",
        "scipy>=1.10.0",
    ],
    entry_points={
        "console_scripts": [
            "sketch-to-cad=sketch_to_cad.server:main",
        ],
    },
)

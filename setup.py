from setuptools import find_packages, setup

setup(
    name="iaas-dbaas-guard",
    version="0.1.0",
    package_dir={"": "src"},
    packages=find_packages(where="src"),
    python_requires=">=3.12",
    install_requires=[
        "requests>=2.32.5",
        "flask>=3.1.2",
        "flask-cors>=6.0.1",
        "PyYAML>=6.0.2",
        "paramiko>=5.0.0",
    ],
    entry_points={"console_scripts": ["guard=guard.cli:main"]},
)

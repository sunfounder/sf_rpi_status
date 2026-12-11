# SF RPi Status

SunFounder Raspberry Pi Status is a tool to get the status of your Raspberry Pi. It has cli commands functions

- [SF RPi Status](#sf-rpi-status)
  - [Installation](#installation)
  - [Usage](#usage)
  - [About SunFounder](#about-sunfounder)
  - [Contact us](#contact-us)


## Installation

```bash
# Install development dependencies
apt-get -y install python3 python3-pip python3-venv git
# Create a virtual environment
python3 -m venv venv
# Install build
pip3 install build

# Clone the repository
git clone https://github.com/sunfounder/sf_rpi_status.git
# Activate the virtual environment
source venv/bin/activate
# build the package
python3 -m build
# Install the package
pip3 install dist/*.whl
```

## Usage

```bash
# Activate the virtual environment
source venv/bin/activate
# Check the status CPU
sf_rpi_status --cpu
# Check all
sf_rpi_status --all
# See more options
sf_rpi_status --help
```

## About SunFounder
SunFounder is a company focused on STEAM education with products like open source robots, development boards, STEAM kit, modules, tools and other smart devices distributed globally. In SunFounder, we strive to help elementary and middle school students as well as hobbyists, through STEAM education, strengthen their hands-on practices and problem-solving abilities. In this way, we hope to disseminate knowledge and provide skill training in a full-of-joy way, thus fostering your interest in programming and making, and exposing you to a fascinating world of science and engineering. To embrace the future of artificial intelligence, it is urgent and meaningful to learn abundant STEAM knowledge.

## Contact us
website:
    www.sunfounder.com

E-mail:
    service@sunfounder.com

### Optional NVMe SMART health metrics

The `get_nvme_health_metrics()` helper returns
scalar SMART health metrics for detected NVMe
controllers.

It uses the optional `smartctl` executable with
read-only JSON health and attribute queries.

    from sf_rpi_status import get_nvme_health_metrics

    metrics = get_nvme_health_metrics()

Available metrics include temperature, SMART health,
percentage used, spare capacity, critical warnings,
power-on hours, power cycles, unsafe shutdowns,
media errors, error log entries, controller busy time,
temperature warning times and data read/write totals.

Metric names are prefixed with the Linux NVMe
controller name, for example `nvme0_media_errors`.

Data totals are expressed in bytes, temperatures in
degrees Celsius and controller busy and temperature
warning times in minutes.

NVMe data units are converted using 512,000 bytes
per unit.

Unavailable metrics are omitted. Missing tools,
insufficient permissions and individual controller
failures do not prevent normal library operation.

The helper does not elevate privileges, modify device
settings or initiate SMART self-tests.

Callers should use a suitable polling interval and
must not treat controller numbers as persistent
hardware identifiers.

#### Numeric precision and downstream consumers

NVMe SMART counters may contain unsigned 128-bit
integers. The collector preserves integer values
without floating-point conversion, truncation,
saturation or wrapping.

Data read/write totals are converted from reported
NVMe data units to bytes using integer arithmetic.

Downstream consumers must account for their own
numeric representation limits, including signed
64-bit time-series database fields and JavaScript
safe integers.

Python JSON encoding preserves the integer values,
but downstream JSON decoders may have more limited
numeric precision.

Unavailable values must not be interpreted as zero.

A valid partial SMART payload can still provide
useful metrics when some commands fail. Invocation
and device-access failures are excluded.

The collector operates using the privileges of
the calling process and does not request additional
permissions.

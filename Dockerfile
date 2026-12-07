FROM python:3.12.11

# Set the working directory to /app
WORKDIR /app

# Copy the current directory contents into the container's /app directory
COPY . /app

# Create logging directory
RUN mkdir /usr/local/share/logs

# Update apt-get
RUN apt update

# Install apt managed sofware
RUN apt -y install git \
    postgresql-client \
    sqlite3 \
    php

# Manage git buffer
RUN git config http.postBuffer 500000000

# Updrade pip
RUN pip install --upgrade pip

# Install the tool
RUN pip install .

###############################################################################
# UCSC liftover chain files
#
# Pre-download GRCh37/GRCh38 chain files into pyliftover's cache.
# This avoids pyliftover's obsolete HTTP download endpoint at runtime.
###############################################################################

RUN set -eux; \
    mkdir -p /root/.pyliftover; \
    curl --fail --location --retry 5 --retry-all-errors \
        --connect-timeout 20 \
        --output /root/.pyliftover/hg19ToHg38.over.chain.gz \
        https://hgdownload.soe.ucsc.edu/goldenPath/hg19/liftOver/hg19ToHg38.over.chain.gz; \
    curl --fail --location --retry 5 --retry-all-errors \
        --connect-timeout 20 \
        --output /root/.pyliftover/hg38ToHg19.over.chain.gz \
        https://hgdownload.soe.ucsc.edu/goldenPath/hg38/liftOver/hg38ToHg19.over.chain.gz; \
    gzip -t /root/.pyliftover/hg19ToHg38.over.chain.gz; \
    gzip -t /root/.pyliftover/hg38ToHg19.over.chain.gz

# Copy the config file into the container home directory
COPY configuration/docker.ini /root/.variantvalidator

# Install LOVD Syntax checker
RUN python -m VariantValidator.bin.setup_lovd_syntax_checker

# Define the entrypoint as an empty command
ENTRYPOINT []

# Start the container with CMD and set Gunicorn timeout to 600 seconds
CMD ["gunicorn", "-b", "0.0.0.0:8000", "--timeout", "600", "app", "--threads=5", "--chdir", "./rest_VariantValidator/"]

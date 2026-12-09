#!/usr/bin/bash -x

PATH=/usr/bin:/usr/sbin/
export PATH

# This will setup the needed directory structure to build RPM packages
# please note that this will not happen in the $GITHUB_WORKSPACE 
# but in the RPMBUILD space instead
rpmdev-setuptree

# Get the version from the SPEC file
MYVER=`grep ^Version signal-desktop.spec |awk '{print $2}'`

# copy the also needed patch file(s) to the RPMBUILD space
# again this is different from the $GITHUB_WORKSPACE
cp *.patch /github/home/rpmbuild/SOURCES

# Now download the sources to the correspoding RPMBUILD directory
cp signal-desktop.spec /github/home/rpmbuild/SPECS
cd /github/home/rpmbuild/SOURCES
spectool -g -R /github/home/rpmbuild/SPECS/signal-desktop.spec


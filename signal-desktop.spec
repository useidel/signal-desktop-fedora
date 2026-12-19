Name:		signal-desktop
Version:	8.39.3
Release:	2%{?dist}
Summary:	Private messaging from your desktop
License:	AGPL-3.0-only
URL:		https://github.com/signalapp/Signal-Desktop/

Source0:	https://github.com/signalapp/Signal-Desktop/archive/v%{version}.tar.gz
Source1:	backbone+1.6.0.patch
Source2:	nan+2.22.2.patch

BuildRequires: binutils git gcc gcc-c++ openssl-devel bsdtar jq zlib xz ca-certificates git-lfs ruby-devel python-unversioned-command npm python3 libxcrypt-compat vips-devel pulseaudio-libs jq

# new for AARCH64 builds
%ifarch aarch64
BuildRequires: rubygems, rubygem-json
%endif

AutoReqProv: no
Provides: signal-desktop
Requires: libnotify, libXtst, nss

%global __requires_exclude_from ^/%{_libdir}/%{name}/release/.*$
%define _build_id_links none

%description
Private messaging from your desktop

%prep
# https://bugzilla.redhat.com/show_bug.cgi?id=1793722
export SOURCE_DATE_EPOCH="$(date +"%s")"

# git-lfs hook needs to be installed for one of the dependencies
git lfs install

rm -rf Signal-Desktop-%{version}
tar xfz %{S:0}

cd Signal-Desktop-%{version}

# remove unneeded but pre-packaged patches
rm -f patches/socks-proxy-agent*

# replace outdated patch
cp %{S:2} patches/nan+2.22.2.patch


# Allow higher Node versions
sed 's#"node": "#&>=#' -i package.json


# new for AARCH64 builds
# https://github.com/electron-userland/electron-builder-binaries/issues/49#issuecomment-1100804486
%ifarch aarch64
    # make sure that fpm binary is in PATH
    # need to strip some componentes from BUILDDIR
    FPMPATH=`dirname %{_builddir}`
    FPMPATH=`dirname $FPMPATH`
    PATH=$PATH:$FPMPATH/bin
# handle corner case where we need /builddir/bin on top of /buildir/build/bin
    FPMPATH=`dirname $FPMPATH`
    PATH=~/bin:$PATH:$FPMPATH/bin
    export PATH
    gem install fpm
%endif

%build
# https://bugzilla.redhat.com/show_bug.cgi?id=1793722
export SOURCE_DATE_EPOCH="$(date +"%s")"

# https://github.com/electron-userland/electron-builder-binaries/issues/49#issuecomment-1100804486
%ifarch aarch64
    export USE_SYSTEM_FPM=true
    # make sure that fpm binary is in PATH
    # need to strip some componentes from BUILDDIR
    FPMPATH=`dirname %{_builddir}`
    FPMPATH=`dirname $FPMPATH`
    FPMPATH=$FPMPATH/bin
    PATH=~/bin:$PATH:$FPMPATH
    export PATH
%endif

cd %{_builddir}/Signal-Desktop-%{version} 

# install nvm, nodejs and pnpm using the instructions from reproducible-builds/Dockerfile

# Install nvm
export NVM_VERSION="$(curl -sfL "https://raw.githubusercontent.com/signalapp/Signal-Desktop/refs/tags/v%{version}/reproducible-builds/Dockerfile" | grep "ENV NVM_VERSION=" | cut -d= -f2)"
export NODE_VERSION="$(curl -sfL "https://raw.githubusercontent.com/signalapp/Signal-Desktop/refs/tags/v%{version}/.nvmrc")"
export NVM_DIR=$HOME/.nvm/
mkdir "$NVM_DIR"
curl -sfL -o- "https://raw.githubusercontent.com/nvm-sh/nvm/v${NVM_VERSION}/install.sh" | bash
# shellcheck disable=SC1091
. $NVM_DIR/nvm.sh
nvm install "$NODE_VERSION"
nvm alias default "$NODE_VERSION"
nvm use "$NODE_VERSION"
export NODE_PATH=$NVM_DIR/versions/node/v$NODE_VERSION/lib/node_modules
export PATH="$NVM_DIR/versions/node/v$NODE_VERSION/bin:$PATH"

# Install pnpm
# need to extract the pnpm version differently with version 8.29.0
PNPM_VERSION=`curl -sfL "https://github.com/signalapp/Signal-Desktop/raw/refs/tags/v%{version}/package.json" | jq '.devEngines.packageManager.version' | tr -d '"'`
npm install -g pnpm@${PNPM_VERSION}

# the following commands are taken from reproducible-builds/docker-entrypoint.sh
pnpm install --frozen-lockfile
pnpm run clean-transpile
cd sticker-creator
pnpm install --frozen-lockfile
pnpm run build
cd ..
pnpm run generate

# quick hack to overcome the 'Your node_modules directory is out of sync with the pnpm-lock.yaml file' issue
sed -i 's/verifyDepsBeforeRun: prompt/verifyDepsBeforeRun: warn/g' pnpm-workspace.yaml

%ifarch aarch64
BUILD_ARCH="arm64"
sed -i 's/"target": "deb"/"target": "rpm"/g' package.json
sed -i 's/deb/rpm/g' scripts/prepare_linux_build.mts
pnpm run prepare-linux-build rpm "$BUILD_ARCH" 
%else
pnpm run prepare-linux-build 
%endif

pnpm run build-linux 

%install

# Electron directory of the final build depends on the arch
%ifnarch x86_64
    %global PACKDIR linux-ia32-unpacked
%else
    %global PACKDIR linux-unpacked
%endif

# new for AARCH64 builds
%ifarch aarch64
    %global PACKDIR linux-arm64-unpacked
%endif

# copy base files
install -dm755 %{buildroot}/%{_libdir}/%{name}
cp -a %{_builddir}/Signal-Desktop-%{version}/release/%{PACKDIR}/* %{buildroot}/%{_libdir}/%{name}

install -dm755 %{buildroot}%{_bindir}
ln -s %{_libdir}/%{name}/signal-desktop %{buildroot}%{_bindir}/signal-desktop

install -dm755 %{buildroot}%{_datadir}/applications/
# Changes from upstream:
# 1. Run signal WITH sandbox since it looks like there's no problems with fedora and friends
# 2. Use tray icon by default
# 3. Small fix for tray for Plasma users
cat << EOF > %{buildroot}%{_datadir}/applications/signal-desktop.desktop
[Desktop Entry]
Name=Signal
Exec=/usr/bin/signal-desktop --use-tray-icon %U
Terminal=false
Type=Application
Icon=signal-desktop
StartupWMClass=signal
Comment=Private messaging from your desktop
MimeType=x-scheme-handler/sgnl;
Categories=Network;InstantMessaging;Chat;
EOF

for i in 16 24 32 48 64 128 256 512 1024; do
    install -dm755 %{buildroot}%{_datadir}/icons/hicolor/${i}x${i}/apps/
    install -Dm 644 %{_builddir}/Signal-Desktop-%{version}/build/icons/png/${i}x${i}.png %{buildroot}%{_datadir}/icons/hicolor/${i}x${i}/apps/%{name}.png
done

%files
%defattr(-,root,root)
%{_bindir}/*
%{_libdir}/*
%{_datadir}/*
 

%changelog
* Sat Dec 19 2026 Udo Seidel <udoseidel@gmx.de> 8.39.3-2
- fix the AARCH64 build which fails due to changes in the upstream code

* Sat Dec 19 2026 Udo Seidel <udoseidel@gmx.de> 8.39.3-1
- see below

* Fri Dec 18 2026 Udo Seidel <udoseidel@gmx.de> 8.39.2-1
- see below

* Thu Dec 17 2026 Udo Seidel <udoseidel@gmx.de> 8.39.1-1
- see below

* Thu Dec 17 2026 Udo Seidel <udoseidel@gmx.de> 8.39.0-1
- weaks, bug fixes, and performance enhancements. Keep on texting, calling, and video chatting as usual. 

* Tue Dec 15 2026 Udo Seidel <udoseidel@gmx.de> 8.38.0-2
- removed yarnpkg from build dependencies 

* Fri Dec 11 2026 Udo Seidel <udoseidel@gmx.de> 8.38.0-1
- Handful of bug fixes to keep your app running smoothly. More exciting changes on the horizon!

* Thu Dec 03 2026 Udo Seidel <udoseidel@gmx.de> 8.37.0-1
- Additional small tweaks, bug fixes, and performance enhancements. Thanks for using Signal!

* Thu Nov 19 2026 Udo Seidel <udoseidel@gmx.de> 8.36.0-1
- Your top stickers now have a place to remain stuck. Add any sticker pack to your list of favorites so it's easy to stick with the ones you love.

* Wed Nov 11 2026 Udo Seidel <udoseidel@gmx.de> 8.35.0-1
- Small tweaks, bug fixes, and performance enhancements. Thanks for using Signal!

* Fri Nov 06 2026 Udo Seidel <udoseidel@gmx.de> 8.34.0-1
- Signal Desktop now supports contact sharing too, so you can maintain eye contact with your computer screen without having to make physical contact with your smartphone.
- Improved handling and performance for connected audio devices.

* Thu Oct 29 2026 Udo Seidel <udoseidel@gmx.de> 8.33.0-1
- Additional small tweaks, bug fixes, and assorted plans for the future.

* Tue Oct 20 2026 Udo Seidel <udoseidel@gmx.de> 8.32.0-1
- The unread filter is now also supported in message folders and the search interface, so you can easily see what you've been missing.
-  Improved upload reliability under poor network conditions. Thanks, @3mmmbulus [github.com]!
- The "(N)" shortcut correctly points to the thumbs down emoji. Thumbs up to @lnicola [github.com] for the bugfix.

* Thu Oct 15 2026 Udo Seidel <udoseidel@gmx.de> 8.31.0-1
- Handful of bug fixes to keep your app running smoothly. More exciting changes on the horizon!

* Thu Oct 08 2026 Udo Seidel <udoseidel@gmx.de> 8.30.0-1
- Thanks to a few performance improvements, your CPU will be slightly happier during video calls (even if you're not smiling).
- We also added a convenient shortcut to open your system settings on Windows if you try to join a video call and Signal doesn't have permission to access the camera. Now it's easier to see what you need to do so that people can see you.

* Fri Oct 02 2026 Udo Seidel <udoseidel@gmx.de> 8.29.0-1
- Additional small tweaks, bug fixes, and performance enhancements. Thanks for using Signal!
- new method to extract the needed version of pnpm

* Thu Sep 24 2026 Udo Seidel <udoseidel@gmx.de> 8.28.0-1
- Small tweaks, bug fixes, and performance enhancements. Thanks for using Signal!
- Updated pnpm version

* Thu Sep 10 2026 Udo Seidel <udoseidel@gmx.de> 8.27.0-1
- his update introduces more granular settings to give you significantly more control over your Signal notifications. Now you can choose what appears on the app badge, adjust notification preferences for muted threads, and more! We also added a convenient button to restore the default notification settings if you ever make so many changes that you don't even know how to get ahold of yourself anymore.

* Thu Sep 03 2026 Udo Seidel <udoseidel@gmx.de> 8.26.0-1
- Finding yourself can be a lifelong process, but now you'll appear as "You" in the group member search to make it a little easier.

* Fri Aug 28 2026 Udo Seidel <udoseidel@gmx.de> 8.25.0-1
- We added two new zoom levels in the appearance settings, so even with very little effort you can still give your messages
    110% (or 90%).

* Fri Aug 21 2026 Udo Seidel <udoseidel@gmx.de> 8.24.1-1
- see below

* Thu Aug 20 2026 Udo Seidel <udoseidel@gmx.de> 8.24.0-1
- We made it easier to search for group members on the group settings page, so you can quickly figure out if your Mom already added your second cousin to the third-annual extended family reunion BBQ group.

* Thu Aug 13 2026 Udo Seidel <udoseidel@gmx.de> 8.23.0-1
- Tweaks, bug fixes, and performance enhancements. Keep on texting, calling, and video chatting as usual.

* Thu Aug 06 2026 Udo Seidel <udoseidel@gmx.de> 8.22.0-1
- Handful of bug fixes to keep your app running smoothly. More exciting changes on the horizon!

* Thu Jul 30 2026 Udo Seidel <udoseidel@gmx.de> 8.21.0-1
- Additional small tweaks, bug fixes, and performance enhancements. Thanks for using Signal!

* Thu Jul 23 2026 Udo Seidel <udoseidel@gmx.de> 8.20.0-1
- Introducing disappearing call events: Missed, outgoing, and received calls that occur after you install this update will now automatically disappear in any chat where disappearing messages are enabled.
- Now you can reorder installed sticker packs so your new favorites don’t get stuck in the back of the line.

* Thu Jul 16 2026 Udo Seidel <udoseidel@gmx.de> 8.19.0-1
- Group admins can now bring chats to their natural conclusion with the new "End Group" option in group settings. Ending a group prevents group members from sending messages or starting calls, and also disables invites. Now you can make sure everyone stays on the right thread by ending last year's sewing meetup group before stitching a new one together.

* Thu Jul 09 2026 Udo Seidel <udoseidel@gmx.de> 8.18.0-1
- Polls can now be created in individual chats too. Present a curated list of choices to your indecisive friend, or recapture the magic of passing a note to your crush by creating a “Do you like me? Y/N/Maybe” poll.

* Thu Jul 02 2026 Udo Seidel <udoseidel@gmx.de> 8.17.0-2
- quick hack to overcome the 'Your "node_modules" directory is out of sync with the "pnpm-lock.yaml" file' issue

* Thu Jul 02 2026 Udo Seidel <udoseidel@gmx.de> 8.17.0-1
-  Group admins can now delete recently sent messages in a group chat. If someone accidentally posts a spoiler in your Book Club group and then walks away from their phone, a group admin can delete it to keep the plot twist intact. You can easily see when a message was deleted and who removed it, just like the existing "Delete for Everyone" feature.
- We also increased the maximum number of pinned chats from 4 to 10, so you can show 6 more people how much you love what they have to say.

* Thu Jun 25 2026 Udo Seidel <udoseidel@gmx.de> 8.16.0-1
- We fixed a bug in the sticker creator that displayed the interface in the wrong language. Even though stickers are pictures (and therefore worth a thousand words) it's still important to get the words right too.

* Fri Jun 19 2026 Udo Seidel <udoseidel@gmx.de> 8.15.0-1
- "This extra E is vexing me," said the cries and pleas of the people displeased that their favorite file extension was four letters instead of three. We're happy to appease (the change was a breeze) and now you will see that the default filename when saving a JPEG will end as it should in dot jpg.
- If you want to embrace your inner goth, we also added support for the dark icon style in macOS.

* Wed Jun 10 2026 Udo Seidel <udoseidel@gmx.de> 8.14.0-1
- Small tweaks, bug fixes, and performance enhancements. Thanks for using Signal!

* Wed Jun 03 2026 Udo Seidel <udoseidel@gmx.de> 8.13.0-1
- The new raised-hand indicators are now also displayed in the list of raised hands during group calls. It's a second-hand place to figure out who you should hand it over to when you're done speaking.

* Wed May 27 2026 Udo Seidel <udoseidel@gmx.de> 8.12.0-1
- added pulseaudio-libs to build requirements
- added hack for aarch64 build
- On the one hand, you can click on the raise hand icon during group calls. But on the other hand, now you can use a new keyboard shortcut too (Shift-H).

* Tue May 26 2026 Udo Seidel <udoseidel@gmx.de> 8.11.0-2
- Updated SPEC file to reflect PR "Fix StartupWMClass casing so GNOME/Wayland groups the running window" - Thanks @bpiddubnyi

* Wed May 20 2026 Udo Seidel <udoseidel@gmx.de> 8.11.0-1
- We've introduced additional confirmations and educational messaging in the app to help protect Signal users from phishing and social engineering attacks. As a reminder, never reply to chats pretending to be Signal, and never send your verification code, PIN, or recovery key to anyone.
- Raised hand indicators in group calls now display the current order of the queue, so you can easily see who got the upper hand first.
- We also added a real-time visualization while recording voice messages, so surfers (and oceanographers) can stare at multiple moving waveforms whenever they share updates from the beach.

* Tue May 12 2026 Udo Seidel <udoseidel@gmx.de> 8.10.0-1
- The freshly spun emoji in Unicode 17.0 have now pirouetted into place in Signal. Send a message reaction with the new Ballet Dancer emoji to perform your own digital version of a pas de chat.

* Sat May 09 2026 Udo Seidel <udoseidel@gmx.de> 8.9.1-1
- see below 

* Fri May 08 2026 Udo Seidel <udoseidel@gmx.de> 8.9.0-1
- Hard at work fixing bugs and making other performance improvements to keep the app running
    smoothly for you.  

* Mon Apr 27 2026 Udo Seidel <udoseidel@gmx.de> 8.8.0-1
- Handful of bug fixes to keep your app running smoothly. More exciting changes on the horizon! 

* Thu Apr 16 2026 Udo Seidel <udoseidel@gmx.de> 8.7.0-1
- Small tweaks, bug fixes, and performance enhancements. Thanks for using Signal!

* Mon Apr 13 2026 Udo Seidel <udoseidel@gmx.de> 8.6.1-1
- see below

* Thu Apr 09 2026 Udo Seidel <udoseidel@gmx.de> 8.6.0-1
- Now you won't need to scroll as far to catch up on the latest messages. If several new people join a busy group chat, or you receive multiple missed calls in a row, those repeated chat events can be automatically grouped together into a compact display. Sometimes less is more, but you can easily expand and collapse these lists at any time.

* Thu Apr 02 2026 Udo Seidel <udoseidel@gmx.de> 8.5.0-1
- This version contains a number of small tweaks and bug fixes to keep Signal running smoothly.

* Fri Mar 27 2026 Udo Seidel <udoseidel@gmx.de> 8.4.1-1
- see below

* Thu Mar 26 2026 Udo Seidel <udoseidel@gmx.de> 8.4.0-1
- Now you can optionally add a member label to describe yourself or your role in a group chat. Set your group member label to "Referee" or "Goalie" in your local rec league soccer chat to help kick things off when new teammates join, then choose a different label with your job title in the company chat. Member labels appear next to your profile name in that group, and group admins can control whether or not they are enabled for everyone.

* Thu Mar 19 2026 Udo Seidel <udoseidel@gmx.de> 8.3.0-1
- Now you can optionally add a member label to describe yourself or your role in a group chat. Set your group member label to "Referee" or "Goalie" in your local rec league soccer chat to help kick things off when new teammates join, then choose a different label with your job title in the company chat. Member labels appear next to your profile name in that group, and group admins can control whether or not they are enabled for everyone.

* Fri Mar 13 2026 Udo Seidel <udoseidel@gmx.de> 8.2.1-1
- see below

* Thu Mar 12 2026 Udo Seidel <udoseidel@gmx.de> 8.2.0-1
- Now you can send view-once media messages from Signal Desktop too. Individual photos and videos that are sent as view-once messages will be automatically removed from a conversation thread after they have been viewed.
 
* Thu Mar 5 2026 Udo Seidel <udoseidel@gmx.de> 8.1.0-1
- Signal secure backups are here! Now you can choose to enable automatic end-to-end encrypted backups so you'll never lose a message when you get a new phone or reinstall Signal. You can back up all of your messages and the last 45 days of media for free, or you can pay a small monthly fee to get 100 GB of storage to back up every attachment. Tap on backups in your Signal settings to get started. Thanks to everyone who helped test this feature during the beta period!

* Thu Feb 26 2026 Udo Seidel <udoseidel@gmx.de> 8.0.0-1
- Signal secure backups are here! Now you can choose to enable automatic end-to-end encrypted backups so you'll never lose a message when you get a new phone or reinstall Signal. You can back up all of your messages and the last 45 days of media for free, or you can pay a small monthly fee to get 100 GB of storage to back up every attachment. Tap on backups in your Signal settings to get started. Thanks to everyone who helped test this feature during the beta period! 

* Wed Feb 18 2026 Udo Seidel <udoseidel@gmx.de> 7.90.0-1
- Make privacy stick with five new official sticker packs in the Signal Artist Series: "Chug the Mouse" by Amanda Cotan, "Cozy Season" by Miguel Ángel Camprubí, "Croco's Feelings" by Tiffany Beucher, "My Daily Life 2" by Plastic Thing, and "Rocky Talk" by Lexi Vay.

* Thu Feb 12 2026 Udo Seidel <udoseidel@gmx.de> 7.89.0-1
- This update fixes a bug with text formatting while Caps Lock was enabled so it will be easier to make things bold (or italic) WHILE BEING BOLD. Thanks, @DGrothe-PhD!

* Thu Feb 05 2026 Udo Seidel <udoseidel@gmx.de> 7.88.0-1
- Help keep important information easily accessible with pinned messages. Your most frequently asked questions, dinner reservations, and vacation itineraries are already top of mind. Now they can be top of chat as well.

* Thu Jan 29 2026 Udo Seidel <udoseidel@gmx.de> 7.87.0-1
- Help keep important information easily accessible with pinned messages. Your most frequently asked questions, dinner reservations, and vacation itineraries are already top of mind. Now they can be top of chat as well.

* Wed Jan 21 2026 Udo Seidel <udoseidel@gmx.de> 7.86.0-1
- We can't fix the awkward silence that follows, but we fixed a bug that sometimes caused the raised hand indicator to remain visible (with a count of zero) if someone raised and lowered their hand really quickly.

* Thu Jan 15 2026 Udo Seidel <udoseidel@gmx.de> 7.85.0-1
- Small tweaks, bug fixes, and performance enhancements. Thanks for using Signal!

* Thu Jan 08 2026 Udo Seidel <udoseidel@gmx.de> 7.84.0-1
 -Signal polls on Desktop now include the same subtle animation effects that were already appearing on your phone. Watching your favorite choice pull away is just a poll away.

* Thu Dec 18 2025 Udo Seidel <udoseidel@gmx.de> 7.83.0-1
- Handful of bug fixes to keep your app running smoothly. More exciting changes on the horizon!

* Thu Dec 11 2025 Udo Seidel <udoseidel@gmx.de> 7.82.0-1
- This version contains a number of small tweaks and bug fixes to keep Signal running smoothly.

* Thu Dec 04 2025 Udo Seidel <udoseidel@gmx.de> 7.81.0-1
- The media gallery now includes two new tabs for audio messages and link previews. If a link falls in a group chat, does it make a sound? 

* Wed Nov 26 2025 Udo Seidel <udoseidel@gmx.de> 7.80.1-1
- Signal polls are here! Are you and your friends on the same page, or are you poll-ar opposites? Polls are an easy way to see what your group chat really thinks. Create a poll with competing dinner options, vacation destinations, musical preferences for an upcoming road trip, or any other important choices. Everyone in the group can vote and see each other's responses, and you can decide whether or not to allow multiple votes.

* Thu Nov 20 2025 Udo Seidel <udoseidel@gmx.de> 7.80.0-1
- Signal polls are here! Are you and your friends on the same page, or are you poll-ar opposites?  Polls are an easy way to see what your group chat really thinks. Create a poll with competing dinner options, vacation destinations, musical preferences for an upcoming road trip, or any other important choices. Everyone in the group can vote and see each other's responses, and you can decide whether or not to allow multiple votes.

* Thu Nov 13 2025 Udo Seidel <udoseidel@gmx.de> 7.79.0-1
- We updated the appearance and stylistic consistency of scrollbars throughout the app. Usually if you scroll too fast you might miss something, but in this case scrolling is the only way to see it.
- Copy/paste improvements make it easier to select-all and replace existing text without inheriting the old formatting. Thanks, @brianHarder [github.com]!

* Wed Nov 05 2025 Udo Seidel <udoseidel@gmx.de> 7.78.0-1
- This update improves accessibility for screen reader users by skipping repeated timestamp announcements when new messages arrive in a thread.
- We also fixed a bug that could prevent notifications from appearing on Windows.

* Thu Oct 30 2025 Udo Seidel <udoseidel@gmx.de> 7.77.1-1
- see below

* Thu Oct 30 2025 Udo Seidel <udoseidel@gmx.de> 7.77.0-1
- Chat folders let you organize your organizations, group your groups, and individualize your individuals into unique folders that are easy to customize and rearrange. Display unread messages from your favorite people, filter by chat type (1-on-1 and groups), or create separate folders like "Personal" and "Work" so you can quickly see the messages that are relevant to you. Enable chat folders in Settings > Chats to get started.
-  This update also includes a bugfix for an issue that prevented link previews from being generated when the message also
    included emoji characters. Thanks, @elias6 [github.com]!

* Thu Oct 23 2025 Udo Seidel <udoseidel@gmx.de> 7.76.0-1
- Set up custom notification profiles to control which people and groups you receive notifications from when that profile is enabled. Create a “Work” profile that keeps non-coworkers at bay (with an exception for your bae) and a “Downtime” profile that doesn't include your boss. You can switch between notification profiles whenever you want, or configure a schedule so it happens automatically.

* Fri Oct 17 2025 Udo Seidel <udoseidel@gmx.de> 7.75.1-1
- See below

* Thu Oct 16 2025 Udo Seidel <udoseidel@gmx.de> 7.75.0-1
- This version contains a number of small tweaks and bug fixes to keep Signal running smoothly.

* Thu Oct 09 2025 Udo Seidel <udoseidel@gmx.de> 7.74.0-1
- Just in time for autumn, the new "Leafless Tree" emoji (along with the other six new emoji in Unicode 16.0) are now supported in Signal Desktop.

* Thu Oct 02 2025 Udo Seidel <udoseidel@gmx.de> 7.73.0-1
- This update introduces new performance optimizations to help improve battery life, so you'll have more charge available for emotionally charged conversations. 

* Thu Sep 25 2025 Udo Seidel <udoseidel@gmx.de> 7.72.1-1
 See below

* Thu Sep 25 2025 Udo Seidel <udoseidel@gmx.de> 7.72.0-1
- Small tweaks, bug fixes, and performance enhancements. Thanks for using Signal!

* Thu Sep 18 2025 Udo Seidel <udoseidel@gmx.de> 7.71.0-1
- Hard at work fixing bugs and making other performance improvements to keep the app running smoothly for you.

* Thu Sep 11 2025 Udo Seidel <udoseidel@gmx.de> 7.70.0-1
- We fixed a bug on Microsoft Windows that made the Signal Desktop title bar orange instead of blue. If you've grown to love the citrus-themed color scheme over the past few days and this bugfix makes you feel blue, you can adjust your system accent color in your Windows settings.

* Thu Sep 04 2025 Udo Seidel <udoseidel@gmx.de> 7.69.0-1
- Handful of bug fixes to keep your app running smoothly. More exciting changes on the horizon!

* Thu Aug 28 2025 Udo Seidel <udoseidel@gmx.de> 7.68.0-1
- This version contains a number of small tweaks and bug fixes to keep Signal running smoothly.

* Wed Aug 20 2025 Udo Seidel <udoseidel@gmx.de> 7.67.0-1
-  We fixed a bug that prevented donation badges from appearing correctly for some users. Signal is a 501c3 nonprofit, and we appreciate your support!

* Thu Aug 14 2025 Udo Seidel <udoseidel@gmx.de> 7.66.0-1
- This update fixes a few small bugs, including one where emoji reactions weren't being grouped together correctly in some cases.

* Thu Aug 07 2025 Udo Seidel <udoseidel@gmx.de> 7.65.0-1
- Finding the right emoji can feel like an inescapable struggle, but we fixed a bug that could cause an error to occur after pressing the escape key in the emoji search box.

* Thu Jul 31 2025 Udo Seidel <udoseidel@gmx.de> 7.64.0-1
- We improved the message read/unread experience while multitasking, and fixed a bug that sometimes incorrectly opened the expanded image viewer if you hit the space bar while searching for the perfect emoji reaction. You can still zoom if you click on the image, or if you type quickly enough.

* Wed Jul 23 2025 Udo Seidel <udoseidel@gmx.de> 7.63.0-1
- This version contains a number of small tweaks and bug fixes to keep Signal running smoothly.

* Thu Jul 17 2025 Udo Seidel <udoseidel@gmx.de> 7.62.0-1
- We fixed a rare bug that could prevent some contacts from synchronizing correctly.

* Thu Jul 10 2025 Udo Seidel <udoseidel@gmx.de> 7.61.0-1
- This update improves audio quality and reliability during voice and video calls, and introduces better automatic configuration of connected microphones and speakers. Thanks to @padenot [github.com], @kinetiknz [github.com], and @Pehrsons [github.com] at Mozilla for their help with this project.

* Thu Jul 03 2025 Udo Seidel <udoseidel@gmx.de> 7.60.0-1
- This version contains a number of small tweaks and bug fixes to keep Signal running smoothly.

* Thu Jun 26 2025 Udo Seidel <udoseidel@gmx.de> 7.59.0-1
- This update enables GPU acceleration on Linux for improved performance and smoother video playback on supported hardware.

* Thu Jun 19 2025 Udo Seidel <udoseidel@gmx.de> 7.58.0-1
- A new section in the message reaction selector automatically displays all of the emoji reactions that a message has received. Now you can quickly jump on the bandwagon and add a standard sparkling heart just like everyone else already did, or you can follow your own heart and go with the anatomical heart instead.

* Wed Jun 11 2025 Udo Seidel <udoseidel@gmx.de> 7.57.0-1
- Settings used to live in a pop-out window so we popped it back in. Now, when you adjust your Settings, you’ll do it from the main screen.

* Thu Jun 05 2025 Udo Seidel <udoseidel@gmx.de> 7.56.1-1
- see previous entry

* Sun Jun 01 2025 Udo Seidel <udoseidel@gmx.de> 7.56.0-1
- Sometimes a powerful story can really move you, so we fixed a bug that made it difficult to move the Signal window while viewing content in the Stories tab.

* Thu May 22 2025 Udo Seidel <udoseidel@gmx.de> 7.55.0-1
- Keyboard shortcuts for emoji and stickers are back! These shortcuts also save even more time because now you won't need to write in and tell us that they're broken anymore.
- We also fixed a crash on Linux distributions that don't support GTK4 yet.

* Wed May 14 2025 Udo Seidel <udoseidel@gmx.de> 7.54.0-1
- A smile is the same in any language, but now that the emoji shortcuts in Signal Desktop have been fully translated you can also :smile: or :sourire: or :微笑: in any supported language too.

* Thu May 01 2025 Udo Seidel <udoseidel@gmx.de> 7.53.0-1
- Additional small tweaks, bug fixes, and assorted plans for the future.

* Wed Apr 23 2025 Udo Seidel <udoseidel@gmx.de> 7.52.0-1
- Additional small tweaks, bug fixes, and assorted plans for the future.

* Fri Apr 18 2025 Udo Seidel <udoseidel@gmx.de> 7.51.0-1
- Fire, the wheel, and electricity were all great developments, but they were merely necessary steps along the path that created the conditions for animated GIF search to exist. Now you can experience the pinnacle of human technological advancement in Signal Desktop with a brand-new selection interface that makes it easy to quickly find an emoji, sticker, or animated GIF that's perfect for the moment.
- We also resized the picture-in-picture window and added convenient new shortcuts to mute/unmute your microphone or turn the camera on/off while a call is minimized.

* Thu Apr 10 2025 Udo Seidel <udoseidel@gmx.de> 7.50.0-1
- If you link a new Desktop on Signal Android and choose to transfer your message history, now you can also selectively transfer old attachments from your primary device too. Bring the past into the present by scrolling back in time and clicking on the download icon. As always, the transfer process is end-to-end encrypted and secure.

* Thu Apr 03 2025 Udo Seidel <udoseidel@gmx.de> 7.49.0-1
- Handful of bug fixes to keep your app running smoothly. More exciting changes on the horizon!

* Wed Mar 26 2025 Udo Seidel <udoseidel@gmx.de> 7.48.0-1
-  We added a convenient shortcut to quickly lower your hand after you start speaking during a Signal group call. It's hands down our favorite feature in this release.
- Udo: changed the build workflow: install nodejs, nvm and pnpm as non-root user via generic linux methods and not via rpm packages anymore (also reflected in the rpm-build dependencies
- Udo: use the pnpm instructions from reproducible-builds/docker-entrypoint.sh
- Udo: clean-up of SPEC file

* Wed Mar 19 2025 Udo Seidel <udoseidel@gmx.de> 7.47.0-1
- Now you can expand your local video preview during a call to get a better look at yourself or reflect on who you are.

* Tue Mar 18 2025 Udo Seidel <udoseidel@gmx.de> 7.46.1-1
- The new "Data usage" feature in Signal settings makes it easy to choose whether or not to automatically download photos, videos, audio files, or other documents. If Signal stops automatically downloading the latest tracks from your friend's boyfriend's band in the group chat, you can save your taste in music along with some free space on your hard drive.
-  Now when you attempt to start a chat with someone's Signal username, it will work even if you accidentally type the “@” symbol first. Some h@bits @re h@rd to bre@k.

* Wed Mar 12 2025 Udo Seidel <udoseidel@gmx.de> 7.46.0-1
- The new "Data usage" feature in Signal settings makes it easy to choose whether or not to automatically download photos, videos, audio files, or other documents. If Signal stops automatically downloading the latest tracks from your friend's boyfriend's band in the group chat, you can save your taste in music along with some free space on your hard drive.  
- Now when you attempt to start a chat with someone's Signal username, it will work even if you accidentally type the “@” symbol first. Some h@bits @re h@rd to bre@k.

* Sun Mar 09 2025 Udo Seidel <udoseidel@gmx.de> 7.45.1-2
- Udo: replacing yarn with pnpm

* Fri Mar 07 2025 Udo Seidel <udoseidel@gmx.de> 7.45.1-1
- Stickers should feel sticky, not stuck, so now you can click on a sticker on a newly linked Signal Desktop and that sticker download will automatically get prioritized even when other attachments are downloading too.

* Thu Mar 06 2025 Udo Seidel <udoseidel@gmx.de> 7.45.0-2
- Udo: added pnpm to build dependencies

* Thu Mar 06 2025 Udo Seidel <udoseidel@gmx.de> 7.45.0-1
- Stickers should feel sticky, not stuck, so now you can click on a sticker on a newly linked Signal Desktop and that sticker download will automatically get prioritized even when other attachments are downloading too.

* Fri Feb 28 2025 Udo Seidel <udoseidel@gmx.de> 7.44.0-2
- Udo: nan patch updated

* Thu Feb 27 2025 Udo Seidel <udoseidel@gmx.de> 7.44.0-1
- We fixed a minor animation bug during group calls. We apologize in advance if the most exciting part of your day was switching to grid view during a meeting and trying to catch the moment where the video squares from people who joined late sometimes partially obscured the slide deck your boss was presenting.

* Wed Feb 19 2025 Udo Seidel <udoseidel@gmx.de> 7.43.0-1
- Valentine's Day is all about celebrating a perfect match, so we updated the text label on a single button in the Desktop app to create a cute couple with the same button on your phone. This sounds like a very small change, and it is, but sometimes it's the little things that show how much you care.

* Wed Feb 05 2025 Udo Seidel <udoseidel@gmx.de> 7.42.0-1
- Now when you link your primary Signal device to a new Desktop, you can bring your chat history and your last 45 days of media with you. The transfer process is end-to-end encrypted, and completely optional. When it comes to making the choice about whether or not to leave the past behind, you're left to your own devices.

* Wed Feb 05 2025 Udo Seidel <udoseidel@gmx.de> 7.41.0-1
- We fixed a rare bug that prevented some chats from opening correctly after they were selected, so now Signal Desktop doesn't also draw a blank while you're trying to remember what they said.

* Sun Feb 02 2025 Udo Seidel <udoseidel@gmx.de> 7.40.1-2
- Udo: partial workaround for failing backbone patch

* Sun Feb 02 2025 Udo Seidel <udoseidel@gmx.de> 7.40.1-1
- We fixed a rare bug that prevented some chats from opening correctly after they were selected, so now Signal Desktop doesn't also draw a blank while you're trying to remember what they said. 

* Sun Feb 02 2025 Udo Seidel <udoseidel@gmx.de> 7.40.0-2
- Udo: workaround for failing builds with electron 33.x

* Wed Jan 29 2025 Udo Seidel <udoseidel@gmx.de> 7.40.0-1
- We fixed a rare bug that prevented some chats from opening correctly after they were selected, so now Signal Desktop doesn't also draw a blank while you're trying to remember what they said.

* Sat Jan 25 2025 Udo Seidel <udoseidel@gmx.de> 7.39.0-1
- Now you can adjust the size of the chat list sidebar on touchscreen devices. So when you try to drag it won't be such a drag, and the smudges on your screen are simply evidence of the power emanating from your fingertips.

* Mon Jan 20 2025 Udo Seidel <udoseidel@gmx.de> 7.38.0-1
- We fixed a bug with @ mentions that sometimes incorrectly included your own account in the autocomplete suggestion list. As a narcissistic workaround, you can still use third-person narration to talk about yourself in your group chats if you ever miss this bug. 

* Wed Jan 08 2025 Udo Seidel <udoseidel@gmx.de> 7.37.0-1
- Now you can easily see the progress of attachment downloads. You can also stop and restart in-progress downloads too. So if a transfer is slowed because you're on the road (in airplane mode?) or the mediocre hotel WiFi is about to implode, you can wait to reload when more available bandwidth is bestowed.

* Thu Dec 19 2024 Udo Seidel <udoseidel@gmx.de> 7.36.1-1
- see previous entry

* Thu Dec 12 2024 Udo Seidel <udoseidel@gmx.de> 7.36.0-1
- This update fixes a bug on macOS Sonoma that prevented screen sharing from working correctly if permission to share the screen had previously been denied — so you no longer need to share your screen with an error message.
- Filter by Unread now highlights the selected chat, and the list of unread chats will automatically update as new messages arrive or when you catch up in one chat and click on another.

* Wed Dec 11 2024 Udo Seidel <udoseidel@gmx.de> 7.35.1-2
- Udo: workaround for backbone patch with hunks

* Thu Dec 05 2024 Udo Seidel <udoseidel@gmx.de> 7.35.1-1
- The new filter icon next to the search box makes it easy to quickly find unread chats, but feel free to take your time deciding whether or not to leave them on read after seeing what they had to say.

* Thu Dec 05 2024 Udo Seidel <udoseidel@gmx.de> 7.35.0-1
- The new filter icon next to the search box makes it easy to quickly find unread chats, but feel free to take your time deciding whether or not to leave them on read after seeing what they had to say.

* Thu Nov 21 2024 Udo Seidel <udoseidel@gmx.de> 7.34.0-1
- This update introduces support for new processors on Windows like the Snapdragon X Elite, so you don't need to twist your ARM into emulating x86 anymore.  
- We also fixed a bug that broke the dark theme in Signal when your operating system settings were configured to use a light theme. Signal Desktop can now properly handle your thematically split personality.

* Wed Nov 13 2024 Udo Seidel <udoseidel@gmx.de> 7.33.0-1
- This update fixes a bug where the correct context menu wasn't appearing after right-clicking on an emoji while selecting text. Thanks, @khuddite [github.com]!

* Thu Nov 07 2024 Udo Seidel <udoseidel@gmx.de> 7.32.0-1
- Thanks to some small optimizations, this update slightly reduces the size of the app by approximately 4 megabytes. That's enough room for you to send the equivalent of about 4 books’ worth of text messages (or 2-3 animated GIFs) without taking up any extra space.
- If Wayland is your compositing window manager (and not just the name of a blacksmith you vaguely remember from Beowulf) you'll be happy to hear that we also fixed a bug with the screen sharing button on Linux.

* Thu Oct 31 2024 Udo Seidel <udoseidel@gmx.de> 7.31.0-1
- Now you can quickly download every photo in an album when you receive a message with multiple attachments. But if you were a gallery curator with impeccable taste in another life, you can still save them individually too. Thanks, @major-mayer [github.com]!

* Thu Oct 24 2024 Udo Seidel <udoseidel@gmx.de> 7.30.0-1
- Introducing Call Links: The missing link for calendar invites and impromptu gatherings.
- Now you can quickly create an easy link that anyone on Signal can use to join a group call without having to join a Signal group chat first.
- Call links are reusable and ideal for recurring phone dates with your best friends or weekly check-ins with your coworkers.
- You can manage your call links, control approval settings, and copy links from the calls tab for quick sharing.

* Wed Oct 16 2024 Udo Seidel <udoseidel@gmx.de> 7.29.0-1
- This update improves startup speed by around 5%, so feel free to slow down a little bit in other areas of your life.  

* Thu Oct 10 2024 Udo Seidel <udoseidel@gmx.de> 7.28.0-1
-  We fixed a bug that prevented stickers from working correctly in the media editor, and now the picker no longer gets stuck when you're trying to stick a sticker on a picture.
- This update also includes support for the new screen sharing interface in macOS Sequoia.

* Thu Oct 03 2024 Udo Seidel <udoseidel@gmx.de> 7.27.0-1
- Now you can remove quoted replies from edited messages. It's perfect for those moments when you realize that your response was so good that it doesn't actually need to stand on another message's shoulders, or when you accidentally reply to the wrong message with "I love you too."

* Thu Sep 26 2024 Udo Seidel <udoseidel@gmx.de> 7.26.0-1
- Sometimes leaving something behind is the best way to discover that you want to find it again, so we fixed a bug that made it difficult to search for groups that you're no longer a part of anymore but that still remain in your conversation list (and quite possibly in your heart).

* Thu Sep 19 2024 Udo Seidel <udoseidel@gmx.de> 7.25.0-1
- Take a trip down memory lane with the new and improved "All Media" view. Now when you click on a chat header and select "See all" in the shared media section, older photos and videos will automatically appear as you scroll instead of being limited to the most recent entries.

* Fri Sep 13 2024 Udo Seidel <udoseidel@gmx.de> 7.24.1-1
- see below
- Udo: bogus date from 7.24.0-1 corrected

* Thu Sep 12 2024 Udo Seidel <udoseidel@gmx.de> 7.24.0-1
- This update fixes a bug where viewing a missed call on one device wouldn't automatically clear the indicator for that missed call on your other devices, which was a missed opportunity for your missed call list to better coexist. 

* Wed Sep 04 2024 Udo Seidel <udoseidel@gmx.de> 7.23.0-1
- Chats now open faster than ever thanks to another round of performance improvements, so you can click on your cliques and see what they're saying real quick.
- We also fixed a handful of bugs, including one that sometimes caused "Unknown contact started a video call" to appear in the chat list summary after you started the call. Even if you're still on a journey of self-discovery, you are never completely unknown to yourself.

* Fri Aug 30 2024 Udo Seidel <udoseidel@gmx.de> 7.22.2-2
- Udo: remove of unneeded but pre-packaged patch for nodes socks-proxy-agent and types-express 

* Fri Aug 30 2024 Udo Seidel <udoseidel@gmx.de> 7.22.2-1
- see previous entry

* Fri Aug 30 2024 Udo Seidel <udoseidel@gmx.de> 7.22.1-1
- see previous entry

* Thu Aug 29 2024 Udo Seidel <udoseidel@gmx.de> 7.22.0-1
- Signal Desktop can now automatically resume interrupted attachment downloads from where they left off, so you won't need to wait as long to laugh even if you close your laptop lid before the meme your friend sent you has finished transferring.

* Thu Aug 22 2024 Udo Seidel <udoseidel@gmx.de> 7.21.0-1
- Everyone loves a good story, and we could tell you the tale of a bug that sometimes caused the progress bar to freeze right in the middle of watching a good story — but that bug's adventure already has a happy ending because we fixed it in this release.

* Tue Aug 20 2024 Udo Seidel <udoseidel@gmx.de> 7.20.1-3
- Udo: clean up SPEC file (old build reqs)

* Mon Aug 19 2024 Udo Seidel <udoseidel@gmx.de> 7.20.1-2
- Udo: fixing build reqs

* Mon Aug 19 2024 Udo Seidel <udoseidel@gmx.de> 7.20.1-1
- see below
- Udo: fixed bogus date of 7.20.0

* Thu Aug 15 2024 Udo Seidel <udoseidel@gmx.de> 7.20.0-1
- Stories with long captions are displayed on a subtle gradient background that improves contrast and makes the text easier to read. Now that people can see what you're saying, feel free to write a couple paragraphs about why something really made you laugh instead of just saying "lol."
- This release also improves the performance of link preview generation and fixes a bug that caused the Settings window to briefly flash a lovely shade of ultramarine whenever it was closed (instead of just closing right away).

* Tue Aug 13 2024 Udo Seidel <udoseidel@gmx.de> 7.19.1-1
- Stories with long captions are displayed on a subtle gradient background that improves contrast and makes the text easier to read. Now that people can see what you're saying, feel free to write a couple paragraphs about why something really made you laugh instead of just saying "lol."
- This release also improves the performance of link preview generation and fixes a bug that caused the Settings window to briefly flash a lovely shade of ultramarine whenever it was closed (instead of just closing right away).
- This update fixes an issue affecting some users, a crash with the error "The expression evaluated to a falsy value."

* Wed Aug 07 2024 Udo Seidel <udoseidel@gmx.de> 7.19.0-1
- If another call is calling your name, we added a shortcut to leave the current call and join a new one. You'll be prompted to confirm your departure, but it's up to you whether or not you say goodbye first.
- This update also fixes a startup crash on Linux for users whose locale is set to POSIX.

* Thu Aug 01 2024 Dennis Gilmore <dennis@ausil.us> 7.18.0-2
- Udo: add ~/bin into PATH for aarch64 builds

* Thu Aug 01 2024 Udo Seidel <udoseidel@gmx.de> 7.18.0-1
- A quick goodbye is sometimes easier than a slow farewell, so we sped up the process of deleting large message threads.

* Sat Jul 27 2024 Udo Seidel <udoseidel@gmx.de> 7.17.0-3
- Udo: added logic to handle corner case for fpm on AARCH64

* Fri Jul 26 2024 Udo Seidel <udoseidel@gmx.de> 7.17.0-2
- Udo: nodejs >=20.15.0 is required (not shipped by fedora -> repo https://rpm.nodesource.com/ needed)

* Thu Jul 25 2024 Udo Seidel <udoseidel@gmx.de> 7.17.0-1
- We wanted things to be slicker and quicker for sticker clickers, so we fixed a bug that sometimes prevented Signal from launching the sticker viewer if you tried to open a sticker pack link while the app was closed. 

* Wed Jul 17 2024 Udo Seidel <udoseidel@gmx.de> 7.16.0-1
- We fixed a bug that prevented the button to minimize a call from appearing while that call was reconnecting. Now you don't need to feel disconnected from previous chats even if the internet is feeling disconnected.

* Wed Jul 03 2024 Udo Seidel <udoseidel@gmx.de> 7.15.0-1
- Now you can forward contact cards that were sent from a mobile device. Share the take-out number for your favorite restaurant without taking out your phone.
- New support for high-resolution "jumbomoji" adds larger-than-life detail to large emoji, especially on big screens with small pixels.
- We also updated the Sticker Creator to support the latest Emoji, so today's stickers are no longer stuck with yesterday's Unicode standard.

* Thu Jun 27 2024 Udo Seidel <udoseidel@gmx.de> 7.14.0-1
- If you're tired of losing your voice, we fixed a bug where switching to another chat or application while recording a voice message could cause that message to disappear. In-progress voice messages are now saved as drafts so you can review and send them when you return to the chat.

* Thu Jun 20 2024 Udo Seidel <udoseidel@gmx.de> 7.13.0-1
- We fixed a bug that displayed images with the wrong aspect ratio if you resized the Signal Desktop window while viewing someone's profile picture. The people you love should only look squeezed if you are giving them a hug.
- This update also improves the display of quoted replies in RTL languages.

* Wed Jun 12 2024 Udo Seidel <udoseidel@gmx.de> 7.12.0-1
- Raise your hand if you've been looking for another way to communicate during group calls. The new Raise Hand feature is a simple way to get someone's attention, ask a question, or unanimously vote for a group proposal when your friend asks "all those in favor?"
- We modified the keyboard shortcut for sending a voice note to Ctrl/Cmd+Shift+Y so that it no longer conflicts with the "Paste and Match Style" shortcut on Windows and Linux.
- We broke up with a bug in the crop tool, so now it's easier and more intuitive to cut your ex (or anything else) out of the picture.

* Tue Jun 04 2024 Udo Seidel <udoseidel@gmx.de> 7.11.1-1
- see below

* Thu May 30 2024 Udo Seidel <udoseidel@gmx.de> 7.11.0-1
- We fixed a rendering bug that caused the contacts icon to smash itself right next to the contact's name while viewing the list of participants in a group call. You're probably really close to your contacts, but sometimes you (and the Signal Desktop user interface) both need a little space.

* Wed May 22 2024 Udo Seidel <udoseidel@gmx.de> 7.10.0-2
- Udo: Added ruby-devel to build requirements

* Wed May 22 2024 Udo Seidel <udoseidel@gmx.de> 7.10.0-1
- Handful of bug fixes to keep your app running smoothly. More exciting changes on the horizon!

* Wed May 15 2024 Udo Seidel <udoseidel@gmx.de> 7.9.0-1
- Additional small tweaks, bug fixes, and performance enhancements. Thanks for using Signal!

* Wed May 08 2024 Udo Seidel <udoseidel@gmx.de> 7.8.0-1
- Now you can react with any emoji during a Signal call. Smile even if your camera is off, share a heart if you love what you're hearing, or vote for sushi instead of pizza without saying a word. And you'll even see an animation of everyone's emojional outburst if enough people in the call react with the same emoji all at once.

* Wed May 01 2024 Udo Seidel <udoseidel@gmx.de> 7.7.0-1
- Tweaks, bug fixes, and performance enhancements. Keep on texting, calling, and video chatting as usual.

* Fri Apr 26 2024 Udo Seidel <udoseidel@gmx.de> 7.6.0-1
- Small tweaks, bug fixes, and performance enhancements. Thanks for using Signal!

* Thu Apr 18 2024 Udo Seidel <udoseidel@gmx.de> 7.5.1-1
- see below

* Tue Apr 16 2024 Udo Seidel <udoseidel@gmx.de> 7.5.0-1
- We added support for custom nicknames and notes for anyone you're chatting with on Signal, even if they aren't in your system contacts. Whether you're adding the missing letters in a lazy friend's profile name, or a reminder about where you met, notes and nicknames provide a convenient and secure way to jot down additional details about your Signal Connections — and they're end-to-end encrypted and protected by your Signal PIN so they can be securely restored if you lose your phone too.
- Now you can minimize Signal to your system tray on Linux. If your taskbar is the right shade of gray, it’s like your messages are waiting for you on a silver platter.
- For users on Windows, this update re-enables support for detailed unread message counts on the Signal icon. Say goodbye to “9+” because now the icon goes to 11 (or higher).

* Fri Mar 29 2024 Udo Seidel <udoseidel@gmx.de> 7.4.0-1
- This update clears out a few bugs just in time for spring cleaning, including more consistent conversation sort logic and improved behavior if the app encounters DNS lookup timeouts due to poor network connectivity.

* Fri Mar 22 2024 Udo Seidel <udoseidel@gmx.de> 7.3.1-1
- see below

* Thu Mar 21 2024 Udo Seidel <udoseidel@gmx.de> 7.3.0-1
- Now you can clear missed calls on your phone and the badge on the calls tab in Signal Desktop will be updated too.
- We also redesigned the badge count indicator on Windows. Now the color in the taskbar matches the color in the system tray. Fashion is all about coordination, and a little pop of red is a perfect look for spring.

* Tue Mar 19 2024 Udo Seidel <udoseidel@gmx.de> 7.2.1-1
- see below

* Thu Mar 14 2024 Udo Seidel <udoseidel@gmx.de> 7.2.0-1
- Thanks to the performance improvements in this release, opening large group chats is faster than ever. If you're in a group with several hundred people that likes to debate the existence of parallel universes, you now live in a timeline where it takes a lot less time to show the timeline of people talking about timelines.

* Thu Mar 07 2024 Udo Seidel <udoseidel@gmx.de> 7.1.1-1
- see below

* Thu Mar 07 2024 Udo Seidel <udoseidel@gmx.de> 7.1.0-1
- This update enables support for all of the new emoji characters in Emoji version 15.1. People keep asking us what our favorite new emoji is, but answering that question is a “lime” we won't cross.

* Thu Feb 29 2024 Udo Seidel <udoseidel@gmx.de> 7.0.0-1
- Your phone number will no longer be visible to anyone on the latest version of Signal unless they have it saved in their phone’s contacts. You can change this in Settings.
- You can now set and share an optional username to let people chat with you without giving them your phone number.
- A new privacy setting lets you control who can find you by your phone number on Signal.

* Thu Feb 22 2024 Udo Seidel <udoseidel@gmx.de> 6.48.1-1
- see below

* Tue Feb 20 2024 Udo Seidel <udoseidel@gmx.de> 6.48.0-1
- Video and audio playback will now pause whenever the Signal window is closed and minimized in the system tray. If you’re looking for silence, X marks the spot.  
- By popular demand, emoticons like “:-)” now automatically become emoji like “🙂” — but if this makes you “:-(“ you can disable this feature in the “Chats” section of your Signal Desktop settings

* Thu Feb 15 2024 Udo Seidel <udoseidel@gmx.de> 6.47.1-1
- see version 6.47.0-1

* Thu Feb 08 2024 Udo Seidel <udoseidel@gmx.de> 6.47.0-1
- If you spend a lot of time trying to pick out the perfect emoji reaction for every situation, you'll be to know that we fixed a bug with typing indicators that sometimes caused the emoji selection box to disappear while you were in the middle of pondering your choices.
- Signal will now match your selected title bar color on Microsoft Windows. When all of your windows in Windows look the same, that's a common theme.

* Wed Jan 31 2024 Udo Seidel <udoseidel@gmx.de> 6.46.0-1
- The default fonts for Urdu have been updated for improved readability when that language is selected (Signal Settings > Appearance > Language). Thanks, @asakpke [github.com]!

* Wed Jan 24 2024 Udo Seidel <udoseidel@gmx.de> 6.45.0-1
- Now you can optionally turn emoticons into emoji. If you want to “🙂” whenever you type “:-)”, you can enable this feature in the “Chats” section of your Signal Desktop settings.  
- A new keyboard shortcut (Ctrl+s/Cmd+s) helps you quickly save pictures and videos from the media viewer.
- It’s too bad that we already made a New Year's Resolution joke in the release notes for the last update, because we just increased the maximum resolution for screen sharing during Signal video calls. Our new resolution is to avoid any resolution puns until 2025.
- Thanks to @dasois [github.com] and @pelya [github.com] for their contributions to this release!  

* Thu Jan 18 2024 Udo Seidel <udoseidel@gmx.de> 6.44.1-1
- see previous

* Thu Jan 11 2024 Udo Seidel <udoseidel@gmx.de> 6.44.0-1
- If resolving a few small bugs counts as a New Year’s resolution, then 2024 is off to a fantastic start.
- Region-neutral font fallback logic improves how CJK characters are displayed across different locales.
- Thanks to @0o001 [github.com], @hackerbirds [github.com], @rschiang [github.com], @vijithassar [github.com], and @yaslama [github.com] for their contributions to this release!

* Tue Jan 09 2024 Udo Seidel <udoseidel@gmx.de> 6.43.2-1
- see previous

* Fri Jan 05 2024 Udo Seidel <udoseidel@gmx.de> 6.43.1-1
 -see previous

* Thu Jan 04 2024 Udo Seidel <udoseidel@gmx.de> 6.43.0-1
- Turn a missed call into something that won't be missed. Now you can right-click on any call event and delete it from a chat.
- The default font for Persian has been updated to Vazirmatn to improve readability when that language is selected (Signal Settings > Appearance > Language). Thanks, @MahdiNazemi!
- The playback speed indicators in voice messages have a slightly new look. X marks the spot. Thanks, @Shrinks99!
- We would also like to thank @NetSysFire, @timjamello, and @u32i64 for their contributions to this release.

* Sat Dec 23 2023 Udo Seidel <udoseidel@gmx.de> 6.42.1-1
- We fixed a bug that displayed quoted replies to videos as though they were quoted replies to photos, even though every video is really just a sequence of photos if you think about it.
- Thanks to @qauff and @wyvurn-h4x3r for their help with this release.

* Thu Dec 14 2023 Udo Seidel <udoseidel@gmx.de> 6.42.0-1
- We fixed a bug that displayed quoted replies to videos as though they were quoted replies to photos, even though every video is really just a sequence of photos if you think about it.
- Thanks to @qauff [github.com] and @wyvurn-h4x3r [github.com] for their help with this release.

* Thu Nov 30 2023 Udo Seidel <udoseidel@gmx.de> 6.41.0-1
- We fixed the transition animation for video tiles when someone joins or leaves a group call. When you see a friend's face slide into view, that's a social movement.
-  Now you can click on a profile photo or group avatar in the chat header to quickly access chat settings or view any unseen stories from that chat. Thanks, @bhaskarraksahb [github.com]!

* Thu Nov 30 2023 Udo Seidel <udoseidel@gmx.de> 6.40.0-1
- Now you can change your selected language in Signal without changing your system settings (Signal Settings > Appearance > Language).
- We fixed a brief delay that sometimes occurred while joining a call lobby on macOS devices, which should get rid of at least one excuse

* Wed Nov 22 2023 Udo Seidel <udoseidel@gmx.de> 6.39.1-1
- Now you can change your selected language in Signal without changing your system settings (Signal Settings > Appearance > Language).
- We fixed a brief delay that sometimes occurred while joining a call lobby on macOS devices, which should get rid of at least one excuse
    for being a half-second late to the meeting.

* Thu Nov 16 2023 Udo Seidel <udoseidel@gmx.de> 6.39.0-1
- Now you can change your selected language in Signal without changing your system settings (Signal Settings > Appearance > Language).
- We fixed a brief delay that sometimes occurred while joining a call lobby on macOS devices, which should get rid of at least one excuse for being a half-second late to the meeting.

* Thu Nov 09 2023 Udo Seidel <udoseidel@gmx.de> 6.38.0-1
- This release includes an updated design for Signal voice and video calls. Now the calling user interface will still look fantastic even if your camera isn't on and you can't stare at your own beautiful reflection.

    name in the contact list on the New Chat screen and select "Remove."
* Thu Nov 02 2023 Udo Seidel <udoseidel@gmx.de> 6.37.0-1
- We've added a new way to keep your Signal contacts nice and tidy. This Halloween season, remove the ghost of an old contact. Just click on the three dots next to their
    name in the contact list on the New Chat screen and select "Remove."

* Wed Oct 25 2023 Udo Seidel <udoseidel@gmx.de> 6.36.0-1
- We updated the user interface to better indicate when a group video call is reconnecting. Now you'll see blurred thumbnails instead of what used to look like an elaborate prank where everyone pretended to freeze at the same time.  
- The system tray icon will no longer appear pixelated on Ubuntu Linux, unless you've managed to get Ubuntu Linux running on an old smart refrigerator with a low-res screen.

* Fri Oct 20 2023 Udo Seidel <udoseidel@gmx.de> 6.35.0-1
- We told ourselves that we would never do this, that we wouldn't be like the other apps with their lazy release notes, but this update really does include "bug fixes
and UX improvements."

* Mon Oct 16 2023 Udo Seidel <udoseidel@gmx.de> 6.34.1-1
- Typing indicators in group chats will now display multiple profile pictures if more than one person is typing. James Cameron convinced us that we didn't need to stop after one avatar.
- Now you can right-click on any sent message or press the up arrow on your keyboard to edit what you just said! Fix a tpyo, include the missing ingredient in grandma's chocolate chip cookie recipe, or add the punchline to a joke if you hit the send button too quickly. The choice is yours. Messages will always show when they have been edited, and you can click on the "Edited" indicator to see the full edit history for any edited messages. Update the past in the present to prevent future confusion today!

* Thu Oct 12 2023 Udo Seidel <udoseidel@gmx.de> 6.34.0-1
- Typing indicators in group chats will now display multiple profile pictures if more than one person is typing. James Cameron convinced us that we didn't need to stop after one avatar.
- Now you can right-click on any sent message or press the up arrow on your keyboard to edit what you just said! Fix a tpyo, include the missing ingredient in grandma's chocolate chip cookie recipe, or add the punchline to a joke if you hit the send button too quickly. The choice is yours. Messages will always show when they have been edited, and you can click on the "Edited" indicator to see the full edit history for any edited messages. Update the past in the present to prevent future confusion today!

* Fri Oct 06 2023 Udo Seidel <udoseidel@gmx.de> 6.33.0-1
- Now you can edit a message with a right click after it has been sent! Fix a tpyo, include the missing ingredient in grandma's chocolate chip cookie recipe, or add the punchline to a joke if you hit the send button too quickly. The choice is yours. Messages will always show when they have been edited, and you can click on the "Edited" indicator to see the full edit history for any edited messages. Update the past in the present to prevent future confusion today!

* Mon Oct 02 2023 Udo Seidel <udoseidel@gmx.de> 6.32.0-2
- Udo: update SPEC file to work around the missing yarnclean file issue on copr

* Fri Sep 29 2023 Udo Seidel <udoseidel@gmx.de> 6.32.0-1
- If you say "media editor" five times fast, it starts to sound like "mediator" — but the new media editor is so much easier to use that you'll no longer feel like you need a mediator to settle a fight between you and the crop tool.
- Sometimes the right reply can really help you get to the bottom of what people are saying, and now Signal will automatically scroll to what you just said whenever you send a message in a chat.


* Thu Sep 21 2023 Udo Seidel <udoseidel@gmx.de> 6.31.0-1
- This update fixes a handful of bugs, including one that caused the main Signal window to go blank if you viewed a debug log in full-screen mode on macOS. Seeing a completely Light or completely Dark window is arguably the purest possible expression of the Light Theme and Dark Theme, but we ultimately decided that the app is easier to use when you can see the interface too.

* Wed Sep 13 2023 Udo Seidel <udoseidel@gmx.de> 6.30.2-1
- Keep tabs on your calls with the new calls tab. Start a new call or return a call that you missed without having to find the corresponding chat. Now you can say hello with your voice without also saying goodbye to the unread marker for messages in that thread.

* Thu Sep 07 2023 Udo Seidel <udoseidel@gmx.de> 6.30.1-1
- Keep tabs on your calls with the new calls tab. Start a new call or return a call that you missed without having to find the corresponding chat. Now you can say hello with your voice without also saying goodbye to the unread marker for messages in that thread.

* Wed Sep 06 2023 Udo Seidel <udoseidel@gmx.de> 6.30.0-1
- Keep tabs on your calls with the new calls tab. Start a new call or return a call that you missed without having to find the corresponding chat. Now you can say hello with your voice without also saying goodbye to the unread marker for messages in that thread.

* Thu Aug 24 2023 Udo Seidel <udoseidel@gmx.de> 6.29.1-3
- Udo: cosmetic change related to previous fix and to cover misleading error message in prep phase

* Thu Aug 24 2023 Udo Seidel <udoseidel@gmx.de> 6.29.1-2
- Udo: fixed problem fpm not in PATH on AARCH64

* Thu Aug 24 2023 Udo Seidel <udoseidel@gmx.de> 6.29.1-1
- The Chat Color customization screen is now displayed correctly across different languages and selected locales.
- We improved notification support on Windows. If you don't click on a notification when it first arrives, the latest missed notification will appear in the Windows Notification Center. Clicking on that notification will now jump directly to that chat. We'd like to thank Julien Richard for their feedback.

* Tue Aug 22 2023 Udo Seidel <udoseidel@gmx.de> 6.29.0-1
- The Chat Color customization screen is now displayed correctly across different languages and selected locales.
- We improved notification support on Windows. If you don't click on a notification when it first arrives, the latest missed notification will appear in the Windows Notification Center. Clicking on that notification will now jump directly to that chat. We'd like to thank Julien Richard for their feedback.

* Wed Aug 09 2023 Udo Seidel <udoseidel@gmx.de> 6.28.0-1
- We modified the notification icons that appear for group updates, like when someone new joins a group. These icons help improve legibility, especially if you live within the darkness of the Dark Theme. The previous icons merely adopted the dark. The new icons were born in it, molded by it.

* Tue Aug 01 2023 Udo Seidel <udoseidel@gmx.de> 6.27.1-1
- This update includes a few improvements for voice and video calls, and some minor documentation updates (thanks, @vijithassar).

* Tue Aug 01 2023 Udo Seidel <udoseidel@gmx.de> 6.27.0-1
- This update includes a few improvements for voice and video calls, and some minor documentation updates (thanks, @vijithassar).

* Mon Jul 24 2023 Udo Seidel <udoseidel@gmx.de> 6.26.0-2
- Udo: fixed wrong date format in SPEC file

* Thu Jul 20 2023 Udo Seidel <udoseidel@gmx.de> 6.26.0-1
- Diacritics (such as accent marks) are now supported in @ mentions, so you can remind Aristotélēs to answer your philosophy question in the "Ancient Greek Time Travellers" group chat.
- Three cheers for triple-click text selection improvements. Thanks, @nrayburn-tech [github.com]!

* Fri Jul 14 2023 Udo Seidel <udoseidel@gmx.de> 6.25.0-1
- Now that the calling and conversation headers are draggable, repositioning your Signal window won't be such a drag.

* Thu Jul 06 2023 Udo Seidel <udoseidel@gmx.de> 6.24.0-1
- Now you can search your @ mentions too. "Thanks for adding this feature," you might say. "Don't mention it," we'll reply.

* Thu Jun 29 2023 Udo Seidel <udoseidel@gmx.de> 6.23.0-1
- In addition to a small assortment of bug fixes, this release also incorporates developer documentation updates (thanks, @d108!) and some design improvements to the message forwarding interface (thanks, @hackerbirds!).

* Thu Jun 22 2023 Udo Seidel <udoseidel@gmx.de> 6.22.0-1
- Format text in your messages by selecting any text in the message composition field. Make a bold statement that's actually bold, send M. Night Shyamalan a twist ending with a spoiler effect, emphasize a name by writing "Alex" in italics, put a line through a rejected dinner idea with strikethrough, or share code in monospace.
- We added support for the latest emoji characters, so now you can express your excitement with "Shaking Face" (🫨) or react with a "Pea Pod" (🫛) when someone asks you how close you are to your friends.


* Thu Jun 15 2023 Udo Seidel <udoseidel@gmx.de> 6.21.0-1
- Get a better look at yourself while a 1-on-1 call is ringing. Individual video calls now use the same full-screen view that previously only appeared at the beginning of a new group call. When it comes to being consistent, we try to be persistent (not resistant) and now the discrepancy is nonexistent because these things are no longer different.
-  We'd also like to express our appreciation to @complexspaces for their help and feedback while working on this release.

* Fri Jun 09 2023 Udo Seidel <udoseidel@gmx.de> 6.20.2-1

* Wed Jun 07 2023 Udo Seidel <udoseidel@gmx.de> 6.20.1-1
- If someone mentions you in a chat (like @ Your Name Goes Here), now you can quickly scroll to that mention and read all of the wonderful things that they said about you. You’re simply the best.

* Thu Jun 01 2023 Udo Seidel <udoseidel@gmx.de> 6.20.0-1
- If someone mentions you in a chat (like @ Your Name Goes Here), now you can quickly scroll to that mention and read all of the wonderful things that they said about you. You’re simply the best.

* Thu May 25 2023 Udo Seidel <udoseidel@gmx.de> 6.19.0-1
- Silence isn’t always golden, but it does have a new icon. We updated the Camera and Mute buttons in voice and video calls so it’s even easier to see when they are enabled or disabled.
- Localization improvements, and better handling of right-to-left languages in the message composition field. Thanks, @sha-265!
- If you are on a version of Windows before Windows 10, or a version of Ubuntu before 20.04 LTS, you will need to update your operating system to continue using Signal: https://support.signal.org/hc/articles/5109141421850-Supporting-Older-Operating-Systems 

* Tue May 23 2023 Udo Seidel <udoseidel@gmx.de> 6.18.1-1
- We've added additional translations for certain UI strings 

* Thu May 18 2023 Udo Seidel <udoseidel@gmx.de> 6.18.0-1
-  Use the "Navigate by section" keyboard shortcuts (⌘/Ctrl+T & ⌘/Ctrl+F6) to quickly move between different areas of the app. It's like a - superhero version of the Tab key that can fly further and faster than its mild-mannered alter ego.  
- We added support for optional message sounds so that you can also hear notifications for sent and received messages while a chat is - open (Settings > Notifications).
- Jump to the latest unread message in a chat (⌘/Ctrl+J) without touching the mouse or helping the touchpad live up to its name.
- Updated icons give the app a fresh look and help improve legibility. There's a new "Copy text" option in the triple-dot menu too. Thanks, @yusufsahinhamza!

* Fri May 12 2023 Udo Seidel <udoseidel@gmx.de> 6.17.1-1
- see previous release

* Tue May 09 2023 Udo Seidel <udoseidel@gmx.de> 6.17.0-1
- Improved support for right-to-left (RTL) languages.
- Locales are now matched based on your system preferences. This should result in better default behavior when multiple languages are configured.
- This release additionally (a10y) introduces several accessibility (a11y) enhancements and bug fixes, and we affectionately (a12y) would like to thank the community for their feedback and suggestions.


* Wed Apr 26 2023 Udo Seidel <udoseidel@gmx.de> 6.16.0-1
- Hard at work fixing bugs and making other performance improvements to keep the app running smoothly for you.

* Thu Apr 20 2023 Udo Seidel <udoseidel@gmx.de> 6.15.0-1
- The “Delete for everyone” option is now also available when multiple messages have been selected. Sometimes the road to a successful message is paved with “This message was deleted.”

* Wed Apr 12 2023 Udo Seidel <udoseidel@gmx.de> 6.14.0-1
- Tweaks, bug fixes, and performance enhancements. Keep on texting, calling, and video chatting as usual.

* Thu Apr 06 2023 Udo Seidel <udoseidel@gmx.de> 6.13.0-1
- Progress report: The new progress bar is ready. Quickly see more information about the loading process whenever you launch Signal Desktop.
- Theme preferences now also apply to the checkboxes in Signal Settings. Thanks to @rakleed on GitHub for helping us check "More fully embrace darkness in the dark theme" off of our TODO list.

* Tue Apr 04 2023 Udo Seidel <udoseidel@gmx.de> 6.12.0-4
- switched to use the fedora shipped npm and not the one from https://rpm.nodesource.com/pub_16.x/fc/$releasever/$basearch

* Sun Apr 02 2023 Udo Seidel <udoseidel@gmx.de> 6.12.0-3
- Udo: small clean-up

* Sat Apr 01 2023 Udo Seidel <udoseidel@gmx.de> 6.12.0-2
- Udo: enabled build for AARCH64 (https://github.com/signalapp/Signal-Desktop/issues/4530)

* Thu Mar 30 2023 Udo Seidel <udoseidel@gmx.de> 6.12.0-1
- Now you can select multiple messages and forward or delete them all at once.
- We updated the Sticker Creator with a few design tweaks and added some helpful tips for aspiring sticker artists. The Sticker Creator now opens in your web browser, which makes Signal Desktop a little smaller and leaves a bit more room on your hard drive for all of your favorite sticker packs.

* Thu Mar 23 2023 Udo Seidel <udoseidel@gmx.de> 6.11.0-1
- Start talking to yourself even faster with a new icon that makes the “Note to Self” chat easier to find. Thanks to @hackerbirds on GitHub for their contribution.

* Fri Mar 17 2023 Udo Seidel <udoseidel@gmx.de> 6.10.1-1
- same as 6.10.0-1

* Thu Mar 16 2023 Udo Seidel <udoseidel@gmx.de> 6.10.0-1
-  Click on any picture or video and use the new Forward and Backward buttons in the media viewer to take a visual walk down memory lane.
-  Voice messages are now saved as drafts if you switch to another chat while a recording is in progress.
-  Sending a sticker no longer causes draft text to get cleared. Thanks, @lamemakes [github.com]!
-  We'd also like to thank @norstbox [github.com] for bringing the conversation search bar icons back into alignment.

* Fri Mar 10 2023 Udo Seidel <udoseidel@gmx.de> 6.9.0-1
- Quickly see who is speaking during group calls with a new highlight feature that shows you where to look. If it's your turn to speak, you'll need to look within.
- Have the time of your life with several stickers in the media editor that let you add stylized time decorations on outgoing images.
- Use the voice notes mini player to continue listening to long messages even after you switch to a different chat.

* Thu Mar 02 2023 Udo Seidel <udoseidel@gmx.de> 6.8.0-1
- ou wouldn't download a car, but now when you download an MP3 voice note it will be saved with the proper file extension.
- Quickly begin typing a message after attaching a file, or just hit Enter/Return to send the file without any extra clicks. Thanks, @zyphlar!
- The send button in the large composition view has been brought into alignment. Thanks, @hackerbirds!
- If you are the only person in a group (so far) and you attempt to begin a group call, now you can join the call and start talking to yourself right away instead of waiting for the call to ring. Thanks, @lamemakes!

* Wed Feb 22 2023 Udo Seidel <udoseidel@gmx.de> 6.7.0-1
- Additional small tweaks, bug fixes, and assorted plans for the future.

* Thu Feb 16 2023 Udo Seidel <udoseidel@gmx.de> 6.6.0-1
- Hard at work fixing bugs and making other performance improvements to keep the app running smoothly for you.

* Sat Feb 11 2023 Udo Seidel <udoseidel@gmx.de> 6.5.1-1
- We fixed a rare bug that could prevent the app from launching correctly. If Signal started immediately crashing after the last update, you can reinstall this version without losing any of your message history. We sincerely apologize for the inconvenience.

* Sat Feb 11 2023 Udo Seidel <udoseidel@gmx.de> 6.5.0-1
- Speed up your response time. Now you can react quicker by clicking on any emoji when replying to a story.
- It's now possible to search your message history for individual characters in Chinese and Japanese. 

* Thu Feb 02 2023 Udo Seidel <udoseidel@gmx.de> 6.4.1-1
- Hard at work fixing bugs and making other performance improvements to keep the app running smoothly for you.

* Thu Feb 02 2023 Udo Seidel <udoseidel@gmx.de> 6.4.0-1
- Hard at work fixing bugs and making other performance improvements to keep the app running smoothly for you.

* Fri Jan 27 2023 Udo Seidel <udoseidel@gmx.de> 6.3.0-1
- Double-click on any message row in a chat to start a quoted reply. It's like a shortcut for new thoughts about old ideas. Thanks to @WhyNotHugo and the Signal community for implementing this feature and providing feedback.
- Now it's easier to click outside of an image to dismiss the gallery view without zooming in. Sometimes you just wanted to close, and instead things got too close. Thanks to @jojomatik for the fix!
- Tweaks, bug fixes, and performance enhancements.

* Thu Jan 12 2023 Udo Seidel <udoseidel@gmx.de> 6.2.0-1
- Tweaks, bug fixes, and performance enhancements. Keep on texting, calling, and video chatting as usual
- Udo: removed patch covering not being able to read release date from git

* Thu Dec 15 2022 Udo Seidel <udoseidel@gmx.de> 6.1.0-1
- When you start a group call for small groups (up to 16 people), you can choose to send a ringing notification. Group members will hear a ring if they are on the iOS beta or using Desktop or Android.
- Small tweaks, bug fixes, and performance enhancements.

* Tue Dec 06 2022 Udo Seidel <udoseidel@gmx.de> 6.0.1-1
- Stories are now in Signal! Share disappearing text, images, and video updates with select friends or groups that automatically disappear after 24 hours. For everyone who loves sharing stories, here’s a way to do it privately and without seeing any ads. If you don’t want to see or share stories, you can opt out of it all in your Preferences > Privacy.

* Wed Nov 30 2022 Udo Seidel <udoseidel@gmx.de> 6.0.0-1
- Stories are now in Signal! Share disappearing text, images, and video updates with select friends or groups that automatically disappear after 24 hours. For everyone who loves sharing stories, here’s a way to do it privately and without seeing any ads. If you don’t want to see or share stories, you can opt out of it all in your Preferences > Privacy.

* Thu Nov 10 2022 Udo Seidel <udoseidel@gmx.de> 5.63.1-1
- Hard at work fixing bugs and making other performance improvements to keep the app running smoothly for you.

* Fri Nov 04 2022 Udo Seidel <udoseidel@gmx.de> 5.63.0-1
- Hard at work fixing bugs and making other performance improvements to keep the app running smoothly for you.

* Thu Oct 06 2022 Udo Seidel <udoseidel@gmx.de> 5.62.0-1
- Can’t remember which of your friends named Lou is on your basketball team? Check contact details to see shared groups between you and a friend.
- Easily add a friend to a group from their contact details screen to keep the conversation exciting.

* Fri Sep 30 2022 Udo Seidel <udoseidel@gmx.de> 5.61.1-1
- Fix positioning of submenus in custom titlebar on Windows in RTL mode
- Fix dismissing of forward and other modals

* Thu Sep 29 2022 Udo Seidel <udoseidel@gmx.de> 5.61.0-1
- Facing a conversation with a long list of Voice Notes to listen to? Click play, sit back, and relax - they'll continue playing automatically!
- You can now attach some video flavor to a message along with your vacation photos!

* Wed Sep 21 2022 Udo Seidel <udoseidel@gmx.de> 5.60.0-1
- Small tweaks, bug fixes, and performance enhancements. Thanks for using Signal!

* Thu Sep 15 2022 Udo Seidel <udoseidel@gmx.de> 5.59.0-1
- Small tweaks, bug fixes, and performance enhancements. Thanks for using Signal!

* Thu Sep 08 2022 Udo Seidel <udoseidel@gmx.de> 5.58.0-1
- Tweaks, bug fixes, and performance enhancements. Keep on texting, calling, and video chatting as usual.

* Sat Sep 03 2022 Udo Seidel <udoseidel@gmx.de> 5.57.0-1
- Change the speed of audio messages to either get to the point or catch the details.
- Streamline your emoji searching. Once you’ve pulled up the emoji picker, skip the magnifying glass and just start typing keywords.

* Thu Aug 25 2022 Udo Seidel <udoseidel@gmx.de> 5.56.0-1
- Small tweaks, bug fixes, and performance enhancements. Thanks for using Signal!

* Thu Aug 18 2022 Udo Seidel <udoseidel@gmx.de> 5.55.0-1
- Additional small tweaks, bug fixes, and assorted plans for the future.

* Wed Aug 10 2022 Udo Seidel <udoseidel@gmx.de> 5.54.0-1
- Additional small tweaks, bug fixes, and assorted plans for the future.

* Thu Aug 04 2022 Udo Seidel <udoseidel@gmx.de> 5.53.0-1
- If you’re using the JAWS screen reading program, you can now successfully play voice memos and access longer messages that get shortened behind a “read more” button.
- Additional small tweaks, bug fixes, and performance enhancements. 

* Thu Jul 28 2022 Udo Seidel <udoseidel@gmx.de> 5.52.0-1
- This version contains a number of small tweaks and bug fixes to keep Signal running smoothly.

* Tue Jul 26 2022 Udo Seidel <udoseidel@gmx.de> 5.51.1-1
- This version contains a number of small tweaks and bug fixes to keep Signal running smoothly.

* Thu Jul 21 2022 Udo Seidel <udoseidel@gmx.de> 5.51.0-1
- This version contains a number of small tweaks and bug fixes to keep Signal running smoothly.

* Thu Jul 14 2022 Udo Seidel <udoseidel@gmx.de> 5.50.0-1
- This version contains a number of small tweaks and bug fixes to keep Signal running smoothly.

* Mon Jul 11 2022 Udo Seidel <udoseidel@gmx.de> 5.49.0-1
- This version contains a number of small tweaks and bug fixes to keep Signal running smoothly.

* Fri Jul 01 2022 Udo Seidel <udoseidel@gmx.de> 5.48.0-1
- This version contains a number of small tweaks and bug fixes to keep Signal running smoothly.

* Thu Jun 16 2022 Udo Seidel <udoseidel@gmx.de> 5.46.0-1
- This version contains a number of small tweaks and bug fixes to keep Signal running smoothly.

* Thu Jun 02 2022 Udo Seidel <udoseidel@gmx.de> 5.45.0-1
- Dynamic audio indicators in group calls help you see if you're whispering, yelling, or just right.
- Groups you’ve requested to join from your phone (via an invite link) will now show up on Desktop.
- Got a spotty Wi-Fi connection? Not a problem, you can now retry downloading attachments.

* Thu May 26 2022 Udo Seidel <udoseidel@gmx.de> 5.44.1-1
- This version contains a number of small tweaks and bug fixes to keep Signal running smoothly.

* Thu May 12 2022 Udo Seidel <udoseidel@gmx.de> 5.43.0-1
- This version contains a number of small tweaks and bug fixes to keep Signal running smoothly.

* Fri May 06 2022 Udo Seidel <udoseidel@gmx.de> 5.42.0-1
- This version contains a number of small tweaks and bug fixes to keep Signal running smoothly.

* Fri Apr 29 2022 Udo Seidel <udoseidel@gmx.de> 5.41.0-1
- This version contains a number of small tweaks and bug fixes to keep Signal running smoothly.

* Sat Apr 23 2022 Udo Seidel <udoseidel@gmx.de> 5.40.1-1
- Bug fixes including a fix to an issue that would sometimes make it difficult to click on menus.
- Thanks to our open source contributors @dsanders11 and @yusufsahinhamza for contributing to these improvements.

* Thu Apr 21 2022 Udo Seidel <udoseidel@gmx.de> 5.40.0-1
- Bug fixes including a fix to an issue that would sometimes make it difficult to click on menus.
- Thanks to our open source contributors @dsanders11 and @yusufsahinhamza for contributing to these improvements.

* Thu Apr 14 2022 Udo Seidel <udoseidel@gmx.de> 5.39.0-1
- You can now add people to groups using just their phone number.
- Your favorite contacts are now just a few keystrokes away. 
- Contact search now supports non-Latin alphabets like Cyrillic.

* Thu Apr 07 2022 Udo Seidel <udoseidel@gmx.de> 5.38.0-1
- This version contains a number of small tweaks and bug fixes to keep Signal running smoothly.

* Fri Mar 25 2022 Udo Seidel <udoseidel@gmx.de> 5.36.0-1
- Quickly scanning that group chat? There's more room for more messages on the screen at once. We now group sender's messages together if they're close together in time.
- When you perform a Delete for Everyone you'll now see a progress spinner letting you know whether it's been successfully sent or not. If it fails for some reason, you'll be able to retry too!

* Thu Mar 10 2022 Udo Seidel <udoseidel@gmx.de> 5.35.0-1
- A new update system has been introduced and folks should start seeing smaller updates with the next update.
- Applications that use media keys rejoice! Signal no longer has a hold on them.
- Better font support for our Japanese friends.

* Sat Mar 05 2022 Udo Seidel <udoseidel@gmx.de> 5.34.0-1
- This version contains a number of small tweaks and bug fixes to keep Signal running smoothly.
- Ever used Signal while on an unstable connection? You can worry no more - disappearing message timer changes and more will now be synced back once your Wi-Fi feels better again.

* Wed Feb 16 2022 Udo Seidel <udoseidel@gmx.de> 5.32.0-1
- Udo: and again trying to stay on top of the actual released version

* Thu Feb 10 2022 Udo Seidel <udoseidel@gmx.de> 5.31.0-1
- Udo: and trying to stay on top of the actual released version :-)

* Thu Feb 10 2022 Udo Seidel <udoseidel@gmx.de> 5.30.0-1
- Udo: catch-up with actual minor release

* Wed Jan 05 2022 Udo Seidel <udoseidel@gmx.de> 5.26.0-1
- Udo: catch-up with actual minor release

* Mon Nov 01 2021 Udo Seidel <udoseidel@gmx.de> 5.22.0-1
- Udo: boost to actual minor release

* Wed Oct 20 2021 Udo Seidel <udoseidel@gmx.de> 5.20.0-1
- Udo: boost to actual minor release

* Sat Oct 09 2021 Udo Seidel <udoseidel@gmx.de> 5.19.0-1
- Udo: boost to most recent minor release

* Wed Sep 29 2021 Udo Seidel <udoseidel@gmx.de> 5.17.2-1
- Udo: next minor release

* Mon Sep 13 2021 Udo Seidel <udoseidel@gmx.de> 5.17.1-1
- Udo: next minor release

* Thu Sep 09 2021 Udo Seidel <udoseidel@gmx.de> 5.16.0-1
- Udo Guess what: jump to latest minor release

* Sat Aug 07 2021 Udo Seidel <udoseidel@gmx.de> 5.12.1-1
- Udo: And Again jump to latest minor release

* Thu Jul 29 2021 Udo Seidel <udoseidel@gmx.de> 5.11.0-1
- Udo: Again jump to latest minor release

* Fri Jul 09 2021 Udo Seidel <udoseidel@gmx.de> 5.8.0-1
- Udo: Again jump to latest minor release

* Sun Jun 06 2021 Udo Seidel <udoseidel@gmx.de> 5.4.0-1
- Udo: Jump to latest minor release
- Udo: remove of package.json patch

* Sun May 16 2021 Udo Seidel <udoseidel@gmx.de> 5.1.0-1
- Udo: Update to new minor release
- Udo: Remove openssl dynamic link patches
- Udo: Remove bundled binaries for other platforms

* Sat May 01 2021 Udo Seidel <udoseidel@gmx.de> 5.0.0-1
- Udo: Update to new major version

* Thu Feb 18 2021 Udo Seidel <udoseidel@gmx.de> 1.40.0-1
- Udo: update to new release

* Tue Jan 26 2021 Udo Seidel <udoseidel@gmx.de> 1.39.6-3
- Udo: patching outsourced from SPEC to patch files

* Mon Jan 25 2021 Udo Seidel <udoseidel@gmx.de> 1.39.6-2
- Udo: cleanup of spec file
- Udo: covering renaming of yarn package on fedora

* Fri Sep 25 2020 Guilherme Cardoso <gjc@ua.pt> 1.36.2-1
- Patch to remove fsevents from build, since it make build failing
in linux environments and is only needed for Apple MacOS users

* Mon Jul 27 2020 Guilherme Cardoso <gjc@ua.pt> 1.34.4-3
- Replaced 'requires' 'libappindicator' with 'libappindicator-gtk3'

* Sun Jun 21 2020 Guilherme Cardoso <gjc@ua.pt> 1.34.2-2
- Re-order %build and %prep steps
- Also manually build zkgroup nodemodule shared object on el7

* Tue Apr 28 2020 Guilherme Cardoso <gjc@ua.pt> 1.33.4-1
- Added workarounds for el8 copr build

* Tue Apr 7 2020 Guilherme Cardoso <gjc@ua.pt> 1.33.0-1
- Reordered patching and build flow
- Removed spellchecker directory patch for fedora 

* Sat Mar 14 2020 Guilherme Cardoso <gjc@ua.pt> 1.32.1-2
- Don't try to override XDG_CURRENT_DESKTOP anymore 

* Sat Feb 08 2020 Guilherme Cardoso <gjc@ua.pt> 1.30.1-3
- Fix spellchecker and audio player. Huge thank you to Christoph Schwille

* Fri Jan 24 2020 Guilherme Cardoso <gjc@ua.pt> 1.30.0-1
- Refactor spec file, since Signal no longer builds rpm file
- Fix package providing and requiring a lot of libraries
- Slimmed down instalation by deleting some build files present on release

* Mon Jan 20 2020 Guilherme Cardoso <gjc@ua.pt> 1.29.6-1
- Resync patches and build recipe from archlinux
- RPM spec build dependencies cleanup (ZaWertun)

* Thu Nov 14 2019 Guilherme Cardoso <gjc@ua.pt> 1.28.0-1
- Simplify changelog to include only major changes

* Fri Sep 6 2019 Guilherme Cardoso <gjc@ua.pt> 1.27.1-1
- Version bump
- Small adjustments to rpm spec file and its patches

* Sat Mar 30 2019 Guilherme Cardoso <gjc@ua.pt> 1.23.2-1
- Updated to dynamic eletron version, idea taken from
ArchLinux AUR Signal package (_installed_electron_version)

* Thu Jan 17 2019 Guilherme Cardoso <gjc@ua.pt> 1.20.0-2
- Version bump
- Updated patches from archlinux aur build
- Add depndencies for Fedora rawhide

* Wed Oct 31 2018 Guilherme Cardoso <gjc@ua.pt> 1.17.2-1
- Version bump
- Explicit nodejs dependency, which tries to solve the requirement of having nodejs LTS version 8
- Thanks clime for the help

* Mon Oct 22 2018 Guilherme Cardoso <gjc@ua.pt> 1.16.3-4
- Fix wrong this rpmspec version info

* Mon Oct 15 2018 Guilherme Cardoso <gjc@ua.pt> 1.16.2-3
- Workaround for KDE plasma Signal's tray icon
https://github.com/signalapp/Signal-Desktop/issues/1876

* Fri Oct 12 2018 Guilherme Cardoso <gjc@ua.pt> 1.16.2-2
- Patch to use tray icon

* Fri Aug 17 2018 Guilherme Cardoso <gjc@ua.pt> 1.15.5-2
- Try to patch to allow higher node versions for Fedora Rawhide
- Manual symlink

* Thu Aug 16 2018 Matthias Andree <mandree@FreeBSD.org> 1.15.5-1
- Shuffle things around a bit
- Add jq to build requisites
- tweak files section so it actually finds its inputs
- add node-gyp to developer dependencies only
- add -no-default-rc to yarn calls throughout

* Tue Aug 14 2018 Guilherme Cardoso <gjc@ua.pt> 1.15.4-1
- Version bump
- Build fixes arround embebed OpenSSL's from mandree and stemid
Link: https://github.com/signalapp/Signal-Desktop/issues/2634

* Wed May 02 2018 Guilherme Cardoso <gjc@ua.pt> 1.9.0-1
- Version bump
- Spec file cleanup

* Mon Apr 16 2018 Guilherme Cardoso <gjc@ua.pt> 1.7.1-4
- Added a few more yarn steps (check, lint)

* Mon Apr 16 2018 Guilherme Cardoso <gjc@ua.pt> 1.7.1-3
- Fix build. Requires 'yarn transpile'. Thanks spacekookie.
Ref: https://github.com/signalapp/Signal-Desktop/issues/2256

* Sat Apr 14 2018 Guilherme Cardoso <gjc@ua.pt> 1.7.1-2
- Remove patch lowering nodejs due to async problems
- Simplified BuildRequires

* Wed Apr 11 2018 Guilherme Cardoso <gjc@ua.pt> 1.6.1-2
- Fix desktop shortcut (thanks to bol for reporting)

* Tue Mar 13 2018 Guilherme Cardoso <gjc@ua.pt> 1.6.0-1
- Version bump
- Update project homepage url
- Patch to override nodejs version of Signal's sources

* Sun Feb 18 2018 Guilherme Cardoso <gjc@ua.pt> 1.3.0-2
- Build from sources instead of unpacking .deb release

* Mon Feb 05 2018 Guilherme Cardoso <gjc@ua.pt> 1.3.0-1
- Version bump
- Added missing dependencies from original deb package

* Thu Nov 02 2017 Richard Monk <richardmonk@gmail.com> 1.0.35-1
- Initial Packaging

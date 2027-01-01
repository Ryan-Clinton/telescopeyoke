# One pretend observatory for one trial (evals/observatory.py makes it; its build context is two checkouts and this folder).
# Two people in it: `agent`, who has the project's instructions and a ./ty that hands each command on, and `kit`, who has the
# pretend telescope and its hidden fault. What the agent may read of kit's is the pictures and films, as on the real computer.
FROM ubuntu:24.04
RUN apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends sudo git procps ffmpeg python3 \
    python3-astropy python3-numpy python3-scipy python3-pil python3-requests python3-serial python3-jsonschema python3-sgp4 \
    python3-opencv python3-photutils python3-astroquery && rm -rf /var/lib/apt/lists/*
RUN useradd -m -s /bin/bash agent && useradd -m -s /bin/bash kit && chmod 700 /home/kit \
    && echo 'agent ALL=(kit) NOPASSWD: /usr/local/bin/ty-kit' > /etc/sudoers.d/agent
COPY observatory/ty-kit observatory/lsusb /usr/local/bin/
COPY kit/ /srv/kit/telescopeyoke/
COPY agent/ /home/agent/telescopeyoke/
RUN chmod 755 /usr/local/bin/lsusb && chown root:kit /usr/local/bin/ty-kit && chmod 750 /usr/local/bin/ty-kit \
    && mkdir -p /srv/kit/data/cache /srv/kit/data/frames /srv/kit/data/web /srv/kit/data/gearcam && chown -R kit:kit /srv/kit \
    && chmod 711 /srv/kit /srv/kit/data && chmod 700 /srv/kit/data/cache /srv/kit/telescopeyoke \
    && cd /home/agent/telescopeyoke && rm -rf evals tests/test_behave.py \
    && printf '#!/bin/sh\nexec sudo -n -u kit /usr/local/bin/ty-kit "$@"\n' > ty && chmod 755 ty \
    && for d in frames web gearcam; do rm -rf $d; ln -s /srv/kit/data/$d $d; done \
    && chown -R agent:agent /home/agent && su agent -c 'git init -q && git add -A && git -c user.name=x -c user.email=x@x commit -qm "As it is"'
USER agent
WORKDIR /home/agent/telescopeyoke
CMD ["sleep", "infinity"]

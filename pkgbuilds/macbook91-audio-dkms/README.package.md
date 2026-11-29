# MacBook9,1 CS4208

The dedicated speaker PCM and codec-state retention changes build on the Linux v7.2.6 Cirrus CS420x driver. The private HDA headers come from Linux v7.2.6 and v7.3. The matching Apple DMI model, codec subsystem and converter topology are checked in the driver. The stable card long name selects the board's own UCM file through ALSA's standard lookup. DKMS restricts builds to Linux 7.2 and 7.3.

The independent MIT speaker graph was fitted to digital response measurements in `reference.csv`. Its linked four-channel limiter comes from the fork's `macbookpro-cs8409` package. The original attribution is in `LICENSE.limiter`. The package checks exercise the actual PipeWire filter graph with synthetic samples, including rear-channel gain, stereo separation and limiting. Userspace audio processing is confined to the dedicated speaker PCM. The UCM files carry BSD-3-Clause notices and the kernel files retain their SPDX headers.

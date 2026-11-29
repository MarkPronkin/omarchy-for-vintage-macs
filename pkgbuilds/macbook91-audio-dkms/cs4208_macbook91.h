/* SPDX-License-Identifier: GPL-2.0-or-later */
/* MacBook9,1 digital speaker PCM. Included after cs_init() in cs420x.c. */

#define CS4208_MB91_DAC		0x0a
#define CS4208_MB91_PIN		0x1d
#define CS4208_MB91_HP		0x10
#define CS4208_MB91_PIN_FIRST	0x10
#define CS4208_MB91_PINS		19
#define CS4208_MB91_COEFS		128
#define CS4208_MB91_PINCFG		0x90100110

struct cs4208_mb91 {
	struct mutex lock;
	bool playing;
	bool hp_present;
	bool saved;
	u16 coef[CS4208_MB91_COEFS];
	u32 pincfg[CS4208_MB91_PINS];
};

static bool cs4208_mb91_match(struct hda_codec *codec)
{
	/* 1013:4208 is also reported after the firmware state has been lost. */
	return !codec->modelname &&
		dmi_match(DMI_SYS_VENDOR, "Apple Inc.") &&
		dmi_match(DMI_PRODUCT_NAME, "MacBook9,1") &&
		(codec->core.subsystem_id == 0x106b6500 ||
		 codec->core.subsystem_id == 0x10134208);
}

static int cs4208_mb91_pin(struct hda_codec *codec)
{
	struct cs_spec *spec = codec->spec;
	struct cs4208_mb91 *mb = spec->mb91;

	return snd_hda_codec_write(codec, CS4208_MB91_PIN, 0,
				   AC_VERB_SET_PIN_WIDGET_CONTROL,
				   mb->playing && !mb->hp_present ? PIN_OUT : 0);
}

/*
 * This preserves firmware configuration, not software EQ coefficients.
 * The broad vendor-register restore is an RFC item: the writable subset must
 * be established on hardware before this is proposed as a final patch.
 */
static int cs4208_mb91_save(struct hda_codec *codec)
{
	struct cs_spec *spec = codec->spec;
	struct cs4208_mb91 *mb = spec->mb91;
	unsigned int val;
	int i, err;

	val = snd_hda_codec_read(codec, CS4208_MB91_PIN, 0,
				 AC_VERB_GET_CONFIG_DEFAULT, 0);
	if (val != CS4208_MB91_PINCFG)
		return -ENODATA;

	for (i = 0; i < CS4208_MB91_COEFS; i++) {
		err = snd_hda_codec_write(codec, CS4208_VENDOR_NID, 0,
					 AC_VERB_SET_COEF_INDEX, i);
		if (err < 0)
			return err;
		val = snd_hda_codec_read(codec, CS4208_VENDOR_NID, 0,
					 AC_VERB_GET_PROC_COEF, 0);
		if (val > 0xffff)
			return -EIO;
		mb->coef[i] = val;
	}
	for (i = 0; i < CS4208_MB91_PINS; i++) {
		val = snd_hda_codec_read(codec, CS4208_MB91_PIN_FIRST + i, 0,
					 AC_VERB_GET_CONFIG_DEFAULT, 0);
		if (val == ~0U)
			return -EIO;
		mb->pincfg[i] = val;
	}
	mb->saved = true;
	return 0;
}

static int cs4208_mb91_restore(struct hda_codec *codec)
{
	struct cs_spec *spec = codec->spec;
	struct cs4208_mb91 *mb = spec->mb91;
	int i, byte, err;

	if (!mb->saved)
		return 0;
	err = snd_hda_codec_write(codec, CS4208_VENDOR_NID, 0,
				 AC_VERB_SET_PROC_STATE, 1);
	if (err < 0)
		return err;
	for (i = 0; i < CS4208_MB91_COEFS; i++) {
		err = snd_hda_codec_write(codec, CS4208_VENDOR_NID, 0,
					 AC_VERB_SET_COEF_INDEX, i);
		if (err < 0)
			return err;
		err = snd_hda_codec_write(codec, CS4208_VENDOR_NID, 0,
					 AC_VERB_SET_PROC_COEF, mb->coef[i]);
		if (err < 0)
			return err;
	}
	for (i = 0; i < CS4208_MB91_PINS; i++) {
		for (byte = 0; byte < 4; byte++) {
			err = snd_hda_codec_write(codec,
					 CS4208_MB91_PIN_FIRST + i, 0,
					 AC_VERB_SET_CONFIG_DEFAULT_BYTES_0 + byte,
					 (mb->pincfg[i] >> (byte * 8)) & 0xff);
			if (err < 0)
				return err;
		}
	}
	return 0;
}

static void cs4208_mb91_jack(struct hda_codec *codec,
			    struct hda_jack_callback *cb)
{
	struct cs_spec *spec = codec->spec;
	struct cs4208_mb91 *mb = spec->mb91;
	bool present;

	/* Resume can acquire mb->lock; acquire the PM reference first. */
	snd_hda_power_up_pm(codec);
	present = snd_hda_jack_detect(codec, CS4208_MB91_HP);
	mutex_lock(&mb->lock);
	mb->hp_present = present;
	cs4208_mb91_pin(codec);
	mutex_unlock(&mb->lock);
	snd_hda_power_down_pm(codec);
}

static int cs4208_mb91_prepare(struct hda_pcm_stream *hinfo,
			      struct hda_codec *codec, unsigned int tag,
			      unsigned int format,
			      struct snd_pcm_substream *substream)
{
	struct cs_spec *spec = codec->spec;
	struct cs4208_mb91 *mb = spec->mb91;
	int err;

	/* 44.1 kHz, 16 bit, four TDM slots; also enforced by the PCM caps. */
	if (format != 0x4013 || !tag || tag > 15)
		return -EINVAL;
	mutex_lock(&mb->lock);
	mb->playing = false;
	__snd_hda_codec_cleanup_stream(codec, CS4208_MB91_DAC, 1);
	err = cs4208_mb91_pin(codec);
	if (err < 0)
		goto out;
	if (!mb->saved) {
		err = -ENODATA;
		goto out;
	}
	err = snd_hda_codec_write(codec, CS4208_MB91_DAC, 0,
				 AC_VERB_SET_POWER_STATE, AC_PWRST_D0);
	if (err < 0)
		goto out;
	err = snd_hda_codec_write(codec, CS4208_MB91_DAC, 0,
				 AC_VERB_SET_CVT_CHAN_COUNT, 3);
	if (err < 0)
		goto out;
	err = snd_hda_codec_write(codec, CS4208_MB91_DAC, 0,
				 AC_VERB_SET_DIGI_CONVERT_1,
				 AC_DIG1_ENABLE | AC_DIG1_COPYRIGHT);
	if (err < 0)
		goto out;
	snd_hda_codec_setup_stream(codec, CS4208_MB91_DAC, tag, 0, format);
	mb->playing = true;
	err = cs4208_mb91_pin(codec);
	if (err < 0) {
		mb->playing = false;
		__snd_hda_codec_cleanup_stream(codec, CS4208_MB91_DAC, 1);
	}
out:
	mutex_unlock(&mb->lock);
	return err;
}

static int cs4208_mb91_cleanup(struct hda_pcm_stream *hinfo,
			      struct hda_codec *codec,
			      struct snd_pcm_substream *substream)
{
	struct cs_spec *spec = codec->spec;
	struct cs4208_mb91 *mb = spec->mb91;
	int err;

	mutex_lock(&mb->lock);
	mb->playing = false;
	err = cs4208_mb91_pin(codec);
	__snd_hda_codec_cleanup_stream(codec, CS4208_MB91_DAC, 1);
	mutex_unlock(&mb->lock);
	return err;
}

static const struct hda_pcm_stream cs4208_mb91_pcm = {
	.substreams = 1,
	.channels_min = 4,
	.channels_max = 4,
	.nid = CS4208_MB91_DAC,
	.rates = SNDRV_PCM_RATE_44100,
	.formats = SNDRV_PCM_FMTBIT_S16_LE,
	.maxbps = 16,
	.ops = {
		.prepare = cs4208_mb91_prepare,
		.cleanup = cs4208_mb91_cleanup,
	},
};

static int cs4208_build_pcms(struct hda_codec *codec)
{
	struct cs_spec *spec = codec->spec;
	struct hda_pcm *pcm;
	int err;

	err = snd_hda_gen_build_pcms(codec);
	if (err < 0 || !spec->mb91)
		return err;
	pcm = snd_hda_codec_pcm_new(codec, "CS4208 MacBook Speakers");
	if (!pcm)
		return -ENOMEM;
	pcm->pcm_type = HDA_PCM_TYPE_AUDIO;
	pcm->stream[SNDRV_PCM_STREAM_PLAYBACK] = cs4208_mb91_pcm;
	return 0;
}

static int cs4208_mb91_init(struct hda_codec *codec)
{
	struct cs_spec *spec = codec->spec;
	struct cs4208_mb91 *mb = spec->mb91;
	int err;

	mutex_lock(&mb->lock);
	mb->playing = false;
	mb->hp_present = snd_hda_jack_detect(codec, CS4208_MB91_HP);
	err = snd_hda_codec_write(codec, CS4208_MB91_PIN, 0,
				 AC_VERB_SET_CONNECT_SEL, 0);
	if (err >= 0)
		err = cs4208_mb91_pin(codec);
	mutex_unlock(&mb->lock);
	return err;
}

static int cs4208_mb91_probe(struct hda_codec *codec)
{
	struct cs_spec *spec = codec->spec;
	struct hda_jack_callback *cb;
	hda_nid_t connection;
	int err;

	if (snd_hda_get_connections(codec, CS4208_MB91_PIN, &connection, 1) != 1 ||
	    connection != CS4208_MB91_DAC ||
	    !(get_wcaps(codec, CS4208_MB91_DAC) & AC_WCAP_DIGITAL))
		return -ENODEV;
	spec->mb91 = devm_kzalloc(&codec->core.dev, sizeof(*spec->mb91), GFP_KERNEL);
	if (!spec->mb91)
		return -ENOMEM;
	mutex_init(&spec->mb91->lock);
	err = cs4208_mb91_save(codec);
	if (err < 0)
		codec_warn(codec, "speaker firmware state unavailable (%d); cold boot required\n",
			   err);
	cb = snd_hda_jack_detect_enable_callback(codec, CS4208_MB91_HP,
						cs4208_mb91_jack);
	if (IS_ERR(cb))
		return PTR_ERR(cb);
	/* Give ALSA UCM a stable card-specific configuration lookup. */
	strscpy(codec->card->longname, "MacBook91-CS4208");
	/* The generic parser does not own the digital speaker converter. */
	codec->power_save_node = 0;
	return 0;
}

static int cs4208_suspend(struct hda_codec *codec)
{
	struct cs_spec *spec = codec->spec;

	if (spec->mb91)
		return cs4208_mb91_cleanup(NULL, codec, NULL);
	return 0;
}

static int cs4208_resume(struct hda_codec *codec)
{
	struct cs_spec *spec = codec->spec;
	int err;

	if (spec->mb91) {
		err = cs4208_mb91_restore(codec);
		if (err < 0)
			return err;
	}
	err = cs_init(codec);
	if (err < 0)
		return err;
	snd_hda_regmap_sync(codec);
	return 0;
}

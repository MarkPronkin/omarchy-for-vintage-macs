// SPDX-License-Identifier: MIT
// Build the MacBook9,1 0610:a027 matrix/TRC display profile on Linux.
#include <lcms2.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

// EDID encodes each xy coordinate in units of 1/1024.
static const cmsCIExyYTRIPLE primaries = {
    {669 / 1024.0, 342 / 1024.0, 1.0},
    {307 / 1024.0, 635 / 1024.0, 1.0},
    {150 / 1024.0,  51 / 1024.0, 1.0},
};
static const cmsCIExyY white = {320 / 1024.0, 337 / 1024.0, 1.0};

static cmsBool write_text(cmsHPROFILE profile, cmsTagSignature tag, const char *text)
{
    cmsMLU *mlu = cmsMLUalloc(NULL, 1);
    cmsBool ok = mlu && cmsMLUsetASCII(mlu, "en", "US", text)
                     && cmsWriteTag(profile, tag, mlu);
    if (mlu)
        cmsMLUfree(mlu);
    return ok;
}

// LittleCMS dates new profiles at build time. Use the characterization date
// in the ICC header, then let LittleCMS compute the profile ID over it.
static cmsBool emit_profile(cmsHPROFILE profile)
{
    const unsigned char date[12] = {0x07, 0xea, 0, 11, 0, 29, 0, 0, 0, 0, 0, 0};
    cmsUInt32Number size = 0;
    if (!cmsSaveProfileToMem(profile, NULL, &size) || size < 128)
        return FALSE;
    unsigned char *bytes = malloc(size);
    cmsHPROFILE dated = NULL;
    if (bytes && cmsSaveProfileToMem(profile, bytes, &size)) {
        memcpy(bytes + 24, date, sizeof(date));
        memset(bytes + 40, 0, 4); // Platform-independent ICC profile.
        dated = cmsOpenProfileFromMem(bytes, size);
    }
    cmsBool ok = dated && cmsMD5computeID(dated) && cmsSaveProfileToMem(dated, bytes, &size)
                       && fwrite(bytes, 1, size, stdout) == size;
    if (dated)
        cmsCloseProfile(dated);
    free(bytes);
    return ok;
}

int main(void)
{
    // The panel reports gamma byte 120, i.e. 1 + 120/100 = 2.20.
    cmsToneCurve *gamma = cmsBuildGamma(NULL, 2.20);
    cmsToneCurve *curves[3] = {gamma, gamma, gamma};
    cmsHPROFILE profile = gamma ? cmsCreateRGBProfile(&white, &primaries, curves) : NULL;
    if (gamma)
        cmsFreeToneCurve(gamma);
    if (!profile) {
        fputs("Could not create the RGB display profile.\n", stderr);
        return EXIT_FAILURE;
    }
    cmsSetProfileVersion(profile, 4.3);
    cmsBool ok = write_text(profile, cmsSigProfileDescriptionTag,
                            "MacBook9,1 internal LCD (0610:a027, EDID gamma 2.20)") &&
                 write_text(profile, cmsSigCopyrightTag,
                            "Copyright 2026 MarkPronkin. MIT License.") &&
                 emit_profile(profile);
    cmsCloseProfile(profile);
    if (!ok || fflush(stdout) != 0) {
        fputs("Could not write the ICC profile.\n", stderr);
        return EXIT_FAILURE;
    }
    return EXIT_SUCCESS;
}

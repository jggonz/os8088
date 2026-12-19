#ifndef VXC_AUDIO_H
#define VXC_AUDIO_H

#include <stdint.h>
#include "vxc_host.h"

void vxc_audio_open(void);
void vxc_audio_close(void);
void vxc_audio_poll(void);
void vxc_audio_trigger_events(uint16_t ev_mask, uint8_t collective,
                              uint8_t music_on);
vc_musq_t *vxc_mus_queue(void);
const vc_sndinfo_t *vxc_snd_info(void);

#endif /* VXC_AUDIO_H */

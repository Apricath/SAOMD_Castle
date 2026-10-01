// Addresses are for the pristine saomd6.apk only. Both ABIs were disassembled.
#if defined(__arm__)
#define A_GAME 0x716121
#define A_API 0x75bb7d
#define A_GET_QUEST 0x75e6a1
#define A_PARTY 0x762841
#define A_TEMP_PARTY 0x762889
#define A_UINT_GET 0x5b33bd
#define A_INT_GET 0x5b3a7d
#define A_UINT_SET 0x5b47a9
#define A_INT_SET 0x5bb319
#define A_BATTLE 0x5e6fbd
#define A_NEXT 0x6fa7d9
#define A_UPDATE 0x70ed31
#define A_UPDATE_SLOT 0x1483698
#define A_CONFIGURE 0x717594
#define A_EVENT_STATUS 0x768698
#define O_CHARS 0x74
#define O_CARD_ID 8
#define O_EVENT_MAP 0x1b4
#define O_NEXT_QUEST 0x58
#define O_CLEAR_FLOOR 0x54
#define O_CARD_EVENT 0x1ac
#define O_CARD_USED 0x1b0
#define O_CARD_DEAD 0x1b4
#define O_CARD_LIMIT 0x1b8
#define O_GAME_QUEST 0xf8
#define O_GAME_STAGE 0xb0
#define O_GAME_STATE 0x1f4
#define O_GAME_CLEAR 0x2b0
#define O_OBJECTS 0x150
#define O_PAUSED 0xb8
#define O_PLAYER_ID 0x1328
#define O_HP 0x2a8
#define O_CONTROLLER 0x318
#define O_DESCRIPTOR_EVENT 0x38
#define O_CALLBACK 16
#elif defined(__aarch64__)
#define A_GAME 0xd5c028
#define A_API 0xdce0b0
#define A_GET_QUEST 0xdd3ae8
#define A_PARTY 0xddaacc
#define A_TEMP_PARTY 0xddab30
#define A_UINT_GET 0xb2c870
#define A_INT_GET 0xb2d0c4
#define A_UINT_SET 0xb2e3fc
#define A_INT_SET 0xb38278
#define A_BATTLE 0xb7e540
#define A_NEXT 0xd2f08c
#define A_UPDATE 0xd50e34
#define A_UPDATE_SLOT 0x2295520
#define A_CONFIGURE 0xd5e258
#define A_EVENT_STATUS 0xde4c80
#define O_CHARS 0xe0
#define O_CARD_ID 16
#define O_EVENT_MAP 0x360
#define O_NEXT_QUEST 0x7c
#define O_CLEAR_FLOOR 0x78
#define O_CARD_EVENT 0x2bc
#define O_CARD_USED 0x2c0
#define O_CARD_DEAD 0x2c4
#define O_CARD_LIMIT 0x2c8
#define O_GAME_QUEST 0x1a0
#define O_GAME_STAGE 0x128
#define O_GAME_STATE 0x2f8
#define O_GAME_CLEAR 0x448
#define O_OBJECTS 0x290
#define O_PAUSED 0x170
#define O_PLAYER_ID 0x1c00
#define O_HP 0x3f0
#define O_CONTROLLER 0x488
#define O_DESCRIPTOR_EVENT 0x50
#define O_CALLBACK 32
#endif

static int read_state_byte(uintptr_t base,void *p,int state_kind){
#if defined(__arm__)
 return ((int(*)(void*))(base+(state_kind?0x697011:0x5d88fd)))(p);
#else
 (void)base;(void)state_kind;
 unsigned char *s=p;
 uintptr_t index=~(*(uintptr_t*)(s+16)^*(uintptr_t*)(s+32));
 unsigned char *data=*(unsigned char**)s;
 if(!data||index>1048576)return 0;
 return data[index]^s[9];
#endif
}

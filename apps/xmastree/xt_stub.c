/* xt_stub.c - empty bodies for the seams xt.h declares, so the skeleton
 * builds and runs before the lanes land. Each lane DELETES its stub here in
 * the same commit that adds its module to xmastree.c. Nothing here draws,
 * reads a file or keeps state. */
void xt_room_strip(int x, int y, int w, int h) { (void)x; (void)y; (void)w; (void)h; }
int xt_ui_key(int ascii, int scan) { (void)ascii; (void)scan; return 0; }
int xt_ui_click(int x, int y) { (void)x; (void)y; return 0; }
void xt_ui_mouseup(int x, int y) { (void)x; (void)y; }
void xt_tick(void) { }
void xt_wake(void) { }
void xt_alertdone(int button) { (void)button; }

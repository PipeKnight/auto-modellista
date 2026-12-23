#import <Cocoa/Cocoa.h>
#import <UniformTypeIdentifiers/UniformTypeIdentifiers.h>

static void alert(NSString *message) {
    NSAlert *box = [NSAlert new];
    box.messageText = @"Auto Modellista";
    box.informativeText = message;
    [box runModal];
}

static NSString *chooseDisc(NSString *last) {
    if (last && [[NSFileManager defaultManager] isReadableFileAtPath:last]) {
        NSAlert *box = [NSAlert new];
        box.messageText = @"Auto Modellista";
        box.informativeText = last;
        [box addButtonWithTitle:@"Play"];
        [box addButtonWithTitle:@"Choose another disc…"];
        [box addButtonWithTitle:@"Quit"];
        NSModalResponse button = [box runModal];
        if (button == NSAlertFirstButtonReturn) return last;
        if (button != NSAlertSecondButtonReturn) return nil;
    }
    NSOpenPanel *panel = [NSOpenPanel openPanel];
    panel.message = @"Select your Auto Modellista PS2 ISO or a ZIP containing one ISO.";
    panel.allowedContentTypes = @[[UTType typeWithFilenameExtension:@"iso"], UTTypeZIP];
    panel.allowsMultipleSelection = NO;
    return [panel runModal] == NSModalResponseOK ? panel.URL.path : nil;
}

static int launch(NSArray<NSString *> *args, NSString *work, NSFileHandle *log, NSPanel *progress) {
    NSString *root = [NSBundle.mainBundle.resourcePath stringByAppendingPathComponent:@"source"];
    NSTask *task = [NSTask new];
    NSMutableDictionary *env = NSProcessInfo.processInfo.environment.mutableCopy;
    env[@"PATH"] = [@"/opt/homebrew/bin:/Applications/CMake.app/Contents/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin:"
                    stringByAppendingString:env[@"PATH"] ?: @""];
    env[@"AM_WORK_DIR"] = work;
    env[@"CXX"] = @"/usr/bin/clang++";
    NSString *ready = [work stringByAppendingPathComponent:NSUUID.UUID.UUIDString];
    if (progress) env[@"AM_FINDER_READY"] = ready.lastPathComponent;
    else [env removeObjectForKey:@"AM_FINDER_READY"];
    task.environment = env;
    task.executableURL = [NSURL fileURLWithPath:@"/usr/bin/python3"];
    BOOL packaged = [args.firstObject hasPrefix:@"--"] && ![args.firstObject isEqualToString:@"--help"];
    NSString *script = packaged ? @"scripts/desktop.py" : @"am.py";
    task.arguments = [@[@"-I", @"-B", [root stringByAppendingPathComponent:script]]
                       arrayByAddingObjectsFromArray:args];
    if (log) task.standardOutput = task.standardError = log;
    NSError *error = nil;
    if (![task launchAndReturnError:&error]) {
        if (log) alert(error.localizedDescription);
        else fprintf(stderr, "%s\n", error.localizedDescription.UTF8String);
        return 1;
    }
    if (progress) {
        while (task.running) {
            @autoreleasepool {
                if (progress.visible && [NSFileManager.defaultManager fileExistsAtPath:ready])
                    [progress orderOut:nil];
                NSEvent *event = [NSApp nextEventMatchingMask:NSEventMaskAny
                    untilDate:[NSDate dateWithTimeIntervalSinceNow:0.2]
                    inMode:NSDefaultRunLoopMode dequeue:YES];
                if (event) [NSApp sendEvent:event];
                [NSApp updateWindows];
            }
        }
        [progress orderOut:nil];
        if ([NSFileManager.defaultManager fileExistsAtPath:ready]) {
            [NSFileManager.defaultManager removeItemAtPath:ready error:NULL];
            NSError *writeError = nil;
            if (![args[1] writeToFile:[work stringByAppendingPathComponent:@"disc.txt"]
                           atomically:YES encoding:NSUTF8StringEncoding error:&writeError])
                alert(writeError.localizedDescription);
        }
    } else {
        [task waitUntilExit];
    }
    return task.terminationStatus;
}

int main(int argc, const char **argv) {
    @autoreleasepool {
        NSFileManager *fm = NSFileManager.defaultManager;
        BOOL cli = argc > 1 && strncmp(argv[1], "-psn_", 5) != 0;
        NSString *work = cli ? NSProcessInfo.processInfo.environment[@"AM_WORK_DIR"] : nil;
        if (cli && strncmp(argv[1], "--", 2) == 0) {
            for (int i = 2; i + 1 < argc; ++i)
                if (strcmp(argv[i], "--data-dir") == 0) work = [NSString stringWithUTF8String:argv[i+1]];
        }
        if (!work.length) work = [NSHomeDirectory() stringByAppendingPathComponent:
                                  @"Library/Application Support/Auto Modellista"];
        if (!cli) {
            [NSApplication sharedApplication];
            [NSApp setActivationPolicy:NSApplicationActivationPolicyRegular];
            [NSApp activateIgnoringOtherApps:YES];
        }
        NSError *error = nil;
        if (![fm createDirectoryAtPath:work withIntermediateDirectories:YES attributes:nil error:&error]) {
            if (cli) fprintf(stderr, "%s\n", error.localizedDescription.UTF8String);
            else alert(error.localizedDescription);
            return 1;
        }
        if (cli) {
            if (strcmp(argv[1], "--version") == 0) {
                printf("Auto Modellista %s\n", [[NSBundle.mainBundle objectForInfoDictionaryKey:
                                                @"CFBundleShortVersionString"] UTF8String]);
                return 0;
            }
            return launch([NSProcessInfo.processInfo.arguments subarrayWithRange:NSMakeRange(1, argc-1)], work, nil, nil);
        }
        NSString *remember = [work stringByAppendingPathComponent:@"disc.txt"];
        NSString *disc = chooseDisc([NSString stringWithContentsOfFile:remember encoding:NSUTF8StringEncoding error:NULL]);
        if (!disc) return 0;
        NSString *path = [work stringByAppendingPathComponent:@"launcher.log"];
        if (![fm createFileAtPath:path contents:nil attributes:@{NSFilePosixPermissions: @0600}]) {
            alert(@"Could not open the launcher log.");
            return 1;
        }
        NSFileHandle *log = [NSFileHandle fileHandleForWritingAtPath:path];
        if (!log) { alert(path); return 1; }
        NSPanel *progress = [[NSPanel alloc] initWithContentRect:NSMakeRect(0, 0, 450, 94)
            styleMask:NSWindowStyleMaskTitled | NSWindowStyleMaskMiniaturizable backing:NSBackingStoreBuffered defer:NO];
        progress.title = @"Auto Modellista";
        NSTextField *text = [NSTextField labelWithString:@"Preparing your disc locally. The first build can take several minutes."];
        text.frame = NSMakeRect(20, 42, 415, 38);
        text.lineBreakMode = NSLineBreakByWordWrapping;
        [progress.contentView addSubview:text];
        NSProgressIndicator *bar = [[NSProgressIndicator alloc] initWithFrame:NSMakeRect(20, 18, 410, 18)];
        bar.indeterminate = YES;
        [progress.contentView addSubview:bar];
        [progress center];
        [progress makeKeyAndOrderFront:nil];
        [bar startAnimation:nil];
        [progress displayIfNeeded];
        int status = launch(@[@"play", disc], work, log, progress);
        [log closeFile];
        if (status) {
            alert([NSString stringWithFormat:@"Could not prepare or run the game. Check the ISO and install Xcode Command Line Tools, CMake and Ninja.\n\nLog: %@", path]);
            [NSWorkspace.sharedWorkspace activateFileViewerSelectingURLs:@[[NSURL fileURLWithPath:path]]];
        }
        return status;
    }
}

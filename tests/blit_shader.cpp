#include <webgpu/webgpu.h>
#include <webgpu/wgpu.h>
#include "../runtime/src/gs/gpu/crt.hpp"
#include "../runtime/src/gs/gpu/image.hpp"

#include <cstdio>
#include <cstring>
#include <fstream>
#include <set>
#include <vector>

extern const char kBlitShader[];

namespace {

WGPUInstance instance = nullptr;
WGPUAdapter adapter = nullptr;
WGPUDevice device = nullptr;
int errors = 0;

WGPUStringView view(const char *text) { return WGPUStringView{text, WGPU_STRLEN}; }

void on_error(WGPUDevice const *, WGPUErrorType, WGPUStringView message, void *, void *) {
    ++errors;
    std::fprintf(stderr, "WebGPU validation error: %.*s\n", static_cast<int>(message.length == WGPU_STRLEN ? std::strlen(message.data) : message.length), message.data);
}

bool open_device() {
    WGPUInstanceExtras extras = {};
    extras.chain.sType = static_cast<WGPUSType>(WGPUSType_InstanceExtras);
    extras.backends = WGPUInstanceBackend_Primary;
    WGPUInstanceDescriptor id = WGPU_INSTANCE_DESCRIPTOR_INIT;
    id.nextInChain = &extras.chain;
    instance = wgpuCreateInstance(&id);
    if (!instance) return false;

    bool done = false;
    WGPURequestAdapterOptions options = WGPU_REQUEST_ADAPTER_OPTIONS_INIT;
    options.powerPreference = WGPUPowerPreference_HighPerformance;
    WGPURequestAdapterCallbackInfo acb = WGPU_REQUEST_ADAPTER_CALLBACK_INFO_INIT;
    acb.mode = WGPUCallbackMode_AllowSpontaneous;
    acb.callback = [](WGPURequestAdapterStatus status, WGPUAdapter found, WGPUStringView message, void *out, void *flag) {
        if (status == WGPURequestAdapterStatus_Success) *static_cast<WGPUAdapter *>(out) = found;
        else std::fprintf(stderr, "Adapter request failed: %.*s\n", static_cast<int>(message.length), message.data);
        *static_cast<bool *>(flag) = true;
    };
    acb.userdata1 = &adapter;
    acb.userdata2 = &done;
    wgpuInstanceRequestAdapter(instance, &options, acb);
    while (!done) wgpuInstanceProcessEvents(instance);
    if (!adapter) return false;

    WGPUDeviceDescriptor dd = WGPU_DEVICE_DESCRIPTOR_INIT;
    dd.uncapturedErrorCallbackInfo.callback = on_error;
    done = false;
    WGPURequestDeviceCallbackInfo dcb = WGPU_REQUEST_DEVICE_CALLBACK_INFO_INIT;
    dcb.mode = WGPUCallbackMode_AllowSpontaneous;
    dcb.callback = [](WGPURequestDeviceStatus status, WGPUDevice found, WGPUStringView message, void *out, void *flag) {
        if (status == WGPURequestDeviceStatus_Success) *static_cast<WGPUDevice *>(out) = found;
        else std::fprintf(stderr, "Device request failed: %.*s\n", static_cast<int>(message.length), message.data);
        *static_cast<bool *>(flag) = true;
    };
    dcb.userdata1 = &device;
    dcb.userdata2 = &done;
    wgpuAdapterRequestDevice(adapter, &dd, dcb);
    while (!done) wgpuInstanceProcessEvents(instance);
    return device != nullptr;
}

// Optional local test with one private race capture. Render the real shader
// into a texture, so output size is independent of the desktop resolution.
bool check_picture(const char *file, WGPURenderPipeline pipeline, WGPUBindGroupLayout layout,
                   unsigned width, unsigned height) {
    using namespace ps2::gs::gpu;
    std::ifstream input(file, std::ios::binary);
    std::string magic;
    unsigned w, h, max;
    if (!(input >> magic >> w >> h >> max) || magic != "P6" || w != 640 || h != 448 || max != 255 || input.get() != '\n')
        return false;
    std::vector<std::uint32_t> rgba(w * h);
    for (auto &pixel : rgba) {
        pixel = 0xff000000u;
        if (!input.read(reinterpret_cast<char *>(&pixel), 3)) return false;
    }
    struct Params {
        std::uint32_t w, h, current, previous, blend, width, height, look;
        CrtSettings crt;
        ImageSettings image;
    } params{w, h, 0, 0, 0, width, height, 5, {}, {}};
    static_assert(sizeof(Params) == 64);
    const auto buffer = [](size_t size, WGPUBufferUsage use) {
        WGPUBufferDescriptor desc = WGPU_BUFFER_DESCRIPTOR_INIT;
        desc.size = size;
        desc.usage = use | WGPUBufferUsage_CopyDst;
        return wgpuDeviceCreateBuffer(device, &desc);
    };
    const size_t bytes = width * height * 4;
    WGPUQueue queue = wgpuDeviceGetQueue(device);
    WGPUBuffer pixels = buffer(rgba.size() * 4, WGPUBufferUsage_Storage);
    WGPUBuffer uniform = buffer(sizeof(params), WGPUBufferUsage_Uniform);
    WGPUBuffer read = buffer(bytes, WGPUBufferUsage_MapRead);
    wgpuQueueWriteBuffer(queue, pixels, 0, rgba.data(), rgba.size() * 4);
    WGPUBindGroupEntry entries[] = {WGPU_BIND_GROUP_ENTRY_INIT, WGPU_BIND_GROUP_ENTRY_INIT};
    entries[0].buffer = pixels;
    entries[0].size = rgba.size() * 4;
    entries[1].binding = 1;
    entries[1].buffer = uniform;
    entries[1].size = sizeof(params);
    WGPUBindGroupDescriptor group_desc = WGPU_BIND_GROUP_DESCRIPTOR_INIT;
    group_desc.layout = layout;
    group_desc.entryCount = 2;
    group_desc.entries = entries;
    WGPUBindGroup group = wgpuDeviceCreateBindGroup(device, &group_desc);
    WGPUTextureDescriptor td = WGPU_TEXTURE_DESCRIPTOR_INIT;
    td.format = WGPUTextureFormat_BGRA8Unorm;
    td.size = {width, height, 1};
    td.usage = WGPUTextureUsage_RenderAttachment | WGPUTextureUsage_CopySrc;
    WGPUTexture target = wgpuDeviceCreateTexture(device, &td);
    WGPUTextureView view = wgpuTextureCreateView(target, nullptr);
    std::vector<std::uint32_t> baseline;
    std::set<std::uint64_t> seen;
    bool ok = true;
    for (unsigned mode = 0; mode <= 8 && ok && !errors; ++mode) {
        params.crt.profile = static_cast<CrtProfile>((mode / 2) % 4);
        params.image.filter = static_cast<ImageFilter>(mode % 2);
        wgpuQueueWriteBuffer(queue, uniform, 0, &params, sizeof(params));
        WGPUCommandEncoder encoder = wgpuDeviceCreateCommandEncoder(device, nullptr);
        WGPURenderPassColorAttachment attachment = WGPU_RENDER_PASS_COLOR_ATTACHMENT_INIT;
        attachment.view = view;
        attachment.loadOp = WGPULoadOp_Clear;
        attachment.storeOp = WGPUStoreOp_Store;
        attachment.clearValue = {0, 0, 0, 0};
        WGPURenderPassDescriptor desc = WGPU_RENDER_PASS_DESCRIPTOR_INIT;
        desc.colorAttachmentCount = 1;
        desc.colorAttachments = &attachment;
        WGPURenderPassEncoder pass = wgpuCommandEncoderBeginRenderPass(encoder, &desc);
        wgpuRenderPassEncoderSetPipeline(pass, pipeline);
        wgpuRenderPassEncoderSetBindGroup(pass, 0, group, 0, nullptr);
        wgpuRenderPassEncoderDraw(pass, 3, 1, 0, 0);
        wgpuRenderPassEncoderEnd(pass);
        wgpuRenderPassEncoderRelease(pass);
        WGPUTexelCopyTextureInfo src = WGPU_TEXEL_COPY_TEXTURE_INFO_INIT;
        src.texture = target;
        WGPUTexelCopyBufferInfo dst = WGPU_TEXEL_COPY_BUFFER_INFO_INIT;
        dst.buffer = read;
        dst.layout.bytesPerRow = width * 4; // both test widths are multiples of 64
        dst.layout.rowsPerImage = height;
        wgpuCommandEncoderCopyTextureToBuffer(encoder, &src, &dst, &td.size);
        WGPUCommandBuffer cmd = wgpuCommandEncoderFinish(encoder, nullptr);
        wgpuQueueSubmit(queue, 1, &cmd);
        wgpuCommandBufferRelease(cmd);
        wgpuCommandEncoderRelease(encoder);
        WGPUBufferMapCallbackInfo cb = WGPU_BUFFER_MAP_CALLBACK_INFO_INIT;
        cb.mode = WGPUCallbackMode_AllowProcessEvents;
        cb.callback = [](WGPUMapAsyncStatus result, WGPUStringView, void *out, void *) {
            *static_cast<bool *>(out) = result == WGPUMapAsyncStatus_Success;
        };
        bool mapped = false;
        cb.userdata1 = &mapped;
        wgpuBufferMapAsync(read, WGPUMapMode_Read, 0, bytes, cb);
        wgpuDevicePoll(device, true, nullptr);
        wgpuInstanceProcessEvents(instance);
        if (!mapped) { ok = false; break; }
        const auto *out = static_cast<const std::uint32_t *>(wgpuBufferGetConstMappedRange(read, 0, bytes));
        if (!out) { wgpuBufferUnmap(read); ok = false; break; }
        if (!mode) baseline.assign(out, out + width * height);
        unsigned changed = 0, visible = 0;
        std::uint64_t hash = 14695981039346656037ull;
        for (size_t i = 0; i < baseline.size(); ++i) {
            if (out[i] >> 24 != 255) ok = false;
            if (out[i] & 0x00ffffff) ++visible;
            if (out[i] != baseline[i]) ++changed;
            hash = (hash ^ out[i]) * 1099511628211ull;
        }
        wgpuBufferUnmap(read);
        ok &= visible > baseline.size() / 4;
        ok &= mode == 8 ? changed == 0 : seen.insert(hash).second;
        std::printf("%s %ux%u %s %s: %u changed pixels vs original%s\n", ok ? "PASS" : "FAIL",
                    width, height, crt_profile_name(params.crt.profile), image_filter_name(params.image.filter),
                    changed, mode == 8 ? " after reset" : "");
    }
    wgpuTextureViewRelease(view);
    wgpuTextureRelease(target);
    wgpuBindGroupRelease(group);
    for (auto b : {read, uniform, pixels}) wgpuBufferRelease(b);
    wgpuQueueRelease(queue);
    return ok && !errors;
}

} // namespace

int main(int argc, char **argv) {
    if (!open_device()) {
        std::puts("SKIP no WebGPU adapter is exposed in this environment");
        return 77;
    }

    WGPUShaderSourceWGSL source = WGPU_SHADER_SOURCE_WGSL_INIT;
    source.code = view(kBlitShader);
    WGPUShaderModuleDescriptor md = WGPU_SHADER_MODULE_DESCRIPTOR_INIT;
    md.nextInChain = &source.chain;
    WGPUShaderModule module = wgpuDeviceCreateShaderModule(device, &md);

    WGPUBindGroupLayoutEntry entries[2] = {WGPU_BIND_GROUP_LAYOUT_ENTRY_INIT, WGPU_BIND_GROUP_LAYOUT_ENTRY_INIT};
    entries[0].binding = 0;
    entries[0].visibility = WGPUShaderStage_Fragment;
    entries[0].buffer.type = WGPUBufferBindingType_ReadOnlyStorage;
    entries[1].binding = 1;
    entries[1].visibility = WGPUShaderStage_Fragment;
    entries[1].buffer.type = WGPUBufferBindingType_Uniform;
    WGPUBindGroupLayoutDescriptor ld = WGPU_BIND_GROUP_LAYOUT_DESCRIPTOR_INIT;
    ld.entryCount = 2;
    ld.entries = entries;
    WGPUBindGroupLayout layout = wgpuDeviceCreateBindGroupLayout(device, &ld);
    WGPUPipelineLayoutDescriptor pld = WGPU_PIPELINE_LAYOUT_DESCRIPTOR_INIT;
    pld.bindGroupLayoutCount = 1;
    pld.bindGroupLayouts = &layout;
    WGPUPipelineLayout pipeline_layout = wgpuDeviceCreatePipelineLayout(device, &pld);

    WGPUColorTargetState color = WGPU_COLOR_TARGET_STATE_INIT;
    color.format = WGPUTextureFormat_BGRA8Unorm;
    WGPUFragmentState fragment = WGPU_FRAGMENT_STATE_INIT;
    fragment.module = module;
    fragment.entryPoint = view("fs");
    fragment.targetCount = 1;
    fragment.targets = &color;
    WGPURenderPipelineDescriptor rd = WGPU_RENDER_PIPELINE_DESCRIPTOR_INIT;
    rd.layout = pipeline_layout;
    rd.vertex.module = module;
    rd.vertex.entryPoint = view("vs");
    rd.fragment = &fragment;
    WGPURenderPipeline pipeline = wgpuDeviceCreateRenderPipeline(device, &rd);
    wgpuDevicePoll(device, true, nullptr);

    bool ok = pipeline != nullptr && errors == 0;
    std::printf("%s presentation WGSL compiles and creates a render pipeline\n", ok ? "PASS" : "FAIL");
    if (ok && argc == 2) {
        ok = check_picture(argv[1], pipeline, layout, 2560, 1440) &&
             check_picture(argv[1], pipeline, layout, 3840, 2160);
    }
    if (pipeline) wgpuRenderPipelineRelease(pipeline);
    wgpuPipelineLayoutRelease(pipeline_layout);
    wgpuBindGroupLayoutRelease(layout);
    wgpuShaderModuleRelease(module);
    wgpuDeviceRelease(device);
    wgpuAdapterRelease(adapter);
    wgpuInstanceRelease(instance);
    return ok ? 0 : 1;
}

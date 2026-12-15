"""把 release APK 上传到七牛云，并刷新 CDN。

上传两份：
  YPwd.apk          固定地址，覆盖上传。money 仓库 apps/ypwd/index.html 的下载按钮指向它
  YPwd-v<ver>.apk   带版本号的归档，不会被覆盖，方便回滚和对比

环境变量：QINIU_ACCESS_KEY / QINIU_SECRET_KEY / QINIU_BUCKET / QINIU_DOMAIN / APK_PATH
"""
import os
import sys
import urllib.request

from qiniu import Auth, CdnManager, etag, put_file_v2

LATEST_KEY = "YPwd.apk"
MIME = "application/vnd.android.package-archive"


def env(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        sys.exit(f"::error::缺少环境变量 {name}")
    return value


def upload(auth: Auth, bucket: str, key: str, path: str) -> None:
    # scope 写成 bucket:key 才允许覆盖同名文件
    token = auth.upload_token(bucket, key, 3600)
    # v1 的分片上传返回的 hash 始终是 qetag，可以和本地 etag() 直接比对；v2 分片上传不保证
    ret, info = put_file_v2(token, key, path, mime_type=MIME, version="v1")
    if info.status_code != 200 or not ret or ret.get("key") != key:
        sys.exit(f"::error::上传 {key} 失败：{info}")
    if ret.get("hash") != etag(path):
        sys.exit(f"::error::上传 {key} 后 hash 不一致：远端 {ret.get('hash')}，本地 {etag(path)}")
    print(f"已上传 {key}，hash={ret['hash']}")


def check_download(url: str, size: int) -> None:
    # dl.icey.wang 开了 Referer 防盗链，不带 Referer 会 403，所以模拟从下载页跳转
    referer = os.environ.get("QINIU_REFERER", "https://icey.wang/")
    req = urllib.request.Request(url, method="HEAD", headers={"Referer": referer})
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            length = int(resp.headers.get("Content-Length", "-1"))
    except Exception as e:  # 上传已用 hash 校验过，下载检查失败只告警，不阻断发版
        print(f"::warning::下载地址检查失败（{url}）：{e}")
        return
    if length != size:
        sys.exit(f"::error::{url} 的大小 {length} 与本地 {size} 不一致")
    print(f"下载地址可用：{url}（{size} 字节）")


def main() -> None:
    auth = Auth(env("QINIU_ACCESS_KEY"), env("QINIU_SECRET_KEY"))
    bucket = env("QINIU_BUCKET")
    domain = env("QINIU_DOMAIN").rstrip("/")
    path = env("APK_PATH")
    size = os.path.getsize(path)
    versioned_key = os.path.basename(path)

    upload(auth, bucket, versioned_key, path)
    upload(auth, bucket, LATEST_KEY, path)

    # 带版本号的文件是新 key，CDN 没有缓存，直接校验
    check_download(f"{domain}/{versioned_key}", size)

    # 固定地址被覆盖，需要刷新 CDN 缓存；刷新失败只告警，七牛源站已经是新文件
    latest_url = f"{domain}/{LATEST_KEY}"
    ret, info = CdnManager(auth).refresh_urls([latest_url])
    if ret and ret.get("code") == 200:
        print(f"已提交 CDN 刷新：{latest_url}")
    else:
        print(f"::warning::CDN 刷新失败，旧缓存可能还会保留一段时间：{info}")


if __name__ == "__main__":
    main()

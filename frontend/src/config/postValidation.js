export const MAX_POST_IMAGES = 10;
const MAX_IMAGE_BYTES = 10 * 1024 * 1024;
const MAX_CONTENT_LENGTH = 5_000;

export function validPostImages(selected, retainedCount) {
  return retainedCount + selected.length <= MAX_POST_IMAGES &&
    selected.every((file) =>
      ["image/jpeg", "image/png"].includes(file.type) && file.size <= MAX_IMAGE_BYTES
    );
}

export function validPostContent(content, imageCount) {
  const text = content.trim();
  return (text.length > 0 || imageCount > 0) && Array.from(text).length <= MAX_CONTENT_LENGTH;
}

/** Offers something from the page as a download. */
export function save(content: Blob, name: string) {
  const address = URL.createObjectURL(content), link = document.createElement('a');
  link.href = address;
  link.download = name;
  link.click();
  setTimeout(() => URL.revokeObjectURL(address), 10_000);
}
